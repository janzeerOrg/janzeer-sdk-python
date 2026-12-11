import os
import asyncio
import sys
from decimal import Decimal

# Add src to path so we can import janzeer
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../../src")))

from janzeer import AsyncJanzeerClient, JanzeerRpcWs, is_valid_address, format_jnz
from telegram import Update
from telegram.ext import ApplicationBuilder, ContextTypes, CommandHandler

TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
NODE_URL = os.environ.get("JANZEER_NODE_URL", "https://onion.janzeer.org")
WS_URL = os.environ.get("JANZEER_WS_URL", "wss://onion.janzeer.org/ws")

client = AsyncJanzeerClient(NODE_URL)

async def block(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/block: the latest block (height, hash, transactions, age)."""
    if not update.message:
        return
    try:
        node_info = await client.info()
        tip = node_info.get("tip", {})
        height = tip.get("height")
        block_data = await client.main_blocks.get(height)
        
        if not block_data:
            await update.message.reply_text("❌ Block not found.")
            return

        msg = (
            f"📦 *Latest Block: {height}*\n"
            f"🔗 `0x{block_data['hash']}`\n"
            f"📜 Transactions: {len(block_data.get('transactions', []))}\n"
            f"⏱ Timestamp: {block_data.get('timestamp')}"
        )
        await update.message.reply_text(msg, parse_mode="Markdown")
    except Exception as e:
        await update.message.reply_text(f"❌ Error fetching block: {str(e)}")

async def balance(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/balance <address>: the JNZ balance after validating the address."""
    if not update.message:
        return
    if not context.args:
        await update.message.reply_text("Usage: /balance <address>")
        return
    
    addr = context.args[0]
    if not is_valid_address(addr):
        await update.message.reply_text("❌ Invalid Janzeer address.")
        return
    
    try:
        bal = await client.balance(addr)
        await update.message.reply_text(f"💰 Balance: *{format_jnz(bal)} JNZ*", parse_mode="Markdown")
    except Exception as e:
        await update.message.reply_text(f"❌ Error: {str(e)}")

async def tx(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/tx <hash>: status and, when final, the block."""
    if not update.message:
        return
    if not context.args:
        await update.message.reply_text("Usage: /tx <hash>")
        return
    
    tx_hash = context.args[0]
    if tx_hash.startswith("0x"):
        tx_hash = tx_hash[2:]
        
    try:
        # receipt() returns the execution receipt if committed, else None
        receipt = await client.receipt(tx_hash)
        if receipt:
            status = "Finalized"
            height = receipt.get("blockHeight")
            msg = (
                f"💸 *Transaction: {tx_hash[:8]}...*\n"
                f"📊 Status: {status}\n"
                f"📦 Block: {height}"
            )
        else:
            # If no receipt, it might be pending or unknown
            status = "Pending or Unknown"
            msg = (
                f"💸 *Transaction: {tx_hash[:8]}...*\n"
                f"📊 Status: {status}"
            )
            
        await update.message.reply_text(msg, parse_mode="Markdown")
    except Exception as e:
        await update.message.reply_text(f"❌ Error: {str(e)}")

async def watch_blocks():
    """Background task to watch new blocks."""
    while True:
        try:
            async with await JanzeerRpcWs.connect(WS_URL) as ws:
                async def on_block(b):
                    print(f"New block observed: {b['height']}")
                
                await ws.subscribe_new_blocks(on_block)
                await asyncio.Event().wait()
        except Exception as e:
            print(f"WS error, reconnecting: {e}")
            await asyncio.sleep(5)

if __name__ == "__main__":
    if not TOKEN:
        print("Set TELEGRAM_BOT_TOKEN environment variable.")
        sys.exit(1)
        
    app = ApplicationBuilder().token(TOKEN).build()
    
    app.add_handler(CommandHandler("block", block))
    app.add_handler(CommandHandler("balance", balance))
    app.add_handler(CommandHandler("tx", tx))
    
    # We can run the background watcher in the event loop before run_polling
    # looping_event_loop = asyncio.get_event_loop()
    # looping_event_loop.create_task(watch_blocks())
    
    print("Bot starting...")
    app.run_polling()
