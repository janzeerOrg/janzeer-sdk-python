import os
import sys
from typing import Any

from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes

from janzeer import AsyncJanzeerClient, AsyncJanzeerRpc, JanzeerError, format_jnz, is_valid_address

# Load configuration from environment
TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
NODE_URL = os.environ.get("JANZEER_NODE_URL", "https://onion.janzeer.org")
RPC_URL = os.environ.get("JANZEER_RPC_URL", NODE_URL)

async def block_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/block: the latest block (height, hash, transactions, age)."""
    if not update.message:
        return
    client: AsyncJanzeerClient = context.bot_data["client"]
    rpc: AsyncJanzeerRpc = context.bot_data["rpc"]
    try:
        # Get the latest tip height and hash from RPC
        tip = await rpc.get_tip()
        height = tip["height"]
        block_hash = tip["hash"]

        # Get block details from REST using the hash (as required by the SDK)
        block_data = await client.main_blocks.get(block_hash)

        if not block_data:
            await update.message.reply_text("❌ Block not found.")
            return

        # Calculate transactions count
        tx_count = len(block_data.get("transactions", []))

        msg = (
            f"📦 *Latest Block: {height}*\n"
            f"🔗 `0x{block_hash}`\n"
            f"📜 Transactions: {tx_count}\n"
            f"⏱ Timestamp: {block_data.get('timestamp')}"
        )
        await update.message.reply_text(msg, parse_mode="Markdown")
    except JanzeerError as e:
        await update.message.reply_text(f"❌ SDK Error: {str(e)}")
    except Exception as e:
        await update.message.reply_text(f"❌ Error fetching block: {str(e)}")

async def balance_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/balance <address>: the JNZ balance after validating the address."""
    if not update.message:
        return
    if not context.args:
        await update.message.reply_text("Usage: /balance <address>")
        return

    client: AsyncJanzeerClient = context.bot_data["client"]
    addr = context.args[0]
    if not is_valid_address(addr):
        await update.message.reply_text("❌ Invalid Janzeer address.")
        return

    try:
        # Spendable balance from REST
        bal = await client.balance(addr)
        await update.message.reply_text(f"💰 Balance: *{format_jnz(bal)} JNZ*", parse_mode="Markdown")
    except Exception as e:
        await update.message.reply_text(f"❌ Error: {str(e)}")

async def tx_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/tx <hash>: status and, when final, the block."""
    if not update.message:
        return
    if not context.args:
        await update.message.reply_text("Usage: /tx <hash>")
        return

    rpc: AsyncJanzeerRpc = context.bot_data["rpc"]
    tx_hash = context.args[0]
    if tx_hash.startswith("0x"):
        tx_hash = tx_hash[2:]

    try:
        # Use RPC for a unified transaction view including status
        tx_data = await rpc.get_transaction_by_hash(tx_hash)
        status = tx_data.get("status", "UNKNOWN")

        msg = f"💸 *Transaction: {tx_hash[:8]}...*\n📊 Status: {status}"

        # If finalized, add the block height
        if status == "FINAL":
            height = tx_data.get("blockHeight")
            if height is not None:
                msg += f"\n📦 Block: {height}"

        await update.message.reply_text(msg, parse_mode="Markdown")
    except JanzeerError as e:
        await update.message.reply_text(f"❌ SDK Error: {str(e)}")
    except Exception as e:
        await update.message.reply_text(f"❌ Error: {str(e)}")

async def post_init(application: Any) -> None:
    """Initialize Janzeer clients after the bot starts."""
    application.bot_data["client"] = AsyncJanzeerClient(NODE_URL)
    application.bot_data["rpc"] = AsyncJanzeerRpc(RPC_URL)

async def post_shutdown(application: Any) -> None:
    """Close Janzeer clients before the bot stops."""
    await application.bot_data["client"].aclose()
    await application.bot_data["rpc"].aclose()

def main() -> None:
    if not TOKEN:
        print("Set TELEGRAM_BOT_TOKEN environment variable.")
        sys.exit(1)

    app = ApplicationBuilder().token(TOKEN).post_init(post_init).post_shutdown(post_shutdown).build()

    app.add_handler(CommandHandler("block", block_handler))
    app.add_handler(CommandHandler("balance", balance_handler))
    app.add_handler(CommandHandler("tx", tx_handler))

    print(f"Bot starting (Node: {NODE_URL})...")
    app.run_polling()

if __name__ == "__main__":
    main()
