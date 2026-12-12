import os
import sys
import asyncio
import logging
from datetime import datetime, timezone
from typing import Final

from telegram import Update, BotCommand
from telegram.ext import ApplicationBuilder, ContextTypes, CommandHandler

from janzeer import (
    JanzeerClient,
    JanzeerRpc,
    Account,
    format_jnz,
    wait_for_finality,
)

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
TOKEN: Final[str] = os.getenv("TELEGRAM_BOT_TOKEN")
if not TOKEN:
    sys.stderr.write("Error: TELEGRAM_BOT_TOKEN environment variable not set\n")
    sys.exit(1)

NODE_URL: Final[str] = os.getenv("JANZEER_NODE_URL", "https://onion.janzeer.org")
RPC_URL: Final[str] = os.getenv("JANZEER_RPC_URL", NODE_URL)

client = JanzeerClient(NODE_URL)
rpc = JanzeerRpc(RPC_URL)

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO
)
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Helper utilities
# ---------------------------------------------------------------------------
def _format_age(timestamp: int) -> str:
    """Return a human readable age string for a block timestamp (seconds)."""
    dt = datetime.fromtimestamp(timestamp, tz=timezone.utc)
    delta = datetime.now(tz=timezone.utc) - dt
    seconds = int(delta.total_seconds())
    if seconds < 60:
        return f"{seconds}s"
    minutes = seconds // 60
    if minutes < 60:
        return f"{minutes}m"
    hours = minutes // 60
    if hours < 24:
        return f"{hours}h"
    days = hours // 24
    return f"{days}d"

# ---------------------------------------------------------------------------
# Command handlers
# ---------------------------------------------------------------------------
async def block_cmd(update: Update, _: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /block – show latest block information."""
    try:
        latest = client.block_latest()
        height = latest["height"]
        blk_hash = latest["hash"]
        tx_count = len(latest.get("transactions", []))
        age = _format_age(latest["timestamp"])
        text = (
            f"*Latest Block*\n"
            f"Height: `{height}`\n"
            f"Hash: `{blk_hash}`\n"
            f"Txs: `{tx_count}`\n"
            f"Age: `{age}`"
        )
    except Exception as exc:
        logger.exception("Failed to fetch latest block")
        text = "❌ node not reachable"
    await update.message.reply_markdown_v2(text)

async def balance_cmd(update: Update, _: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /balance <address> – return JNZ balance after validation."""
    args = update.message.text.split()
    if len(args) != 2:
        await update.message.reply_text("Usage: /balance <address>")
        return
    address = args[1]
    try:
        # Validate address using SDK Account helper (checksum conversion)
        acct = Account(address)
        bal = client.balance(acct.address)
        text = f"Balance of `{acct.checksum_address}`: `{format_jnz(bal)}` JNZ"
    except Exception as exc:
        logger.exception("Balance query failed")
        text = "❌ invalid address or node not reachable"
    await update.message.reply_markdown_v2(text)

async def tx_cmd(update: Update, _: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /tx <hash> – show transaction status and final block if applicable."""
    args = update.message.text.split()
    if len(args) != 2:
        await update.message.reply_text("Usage: /tx <hash>")
        return
    tx_hash = args[1].lower().removeprefix("0x")
    try:
        tx = client.tx(tx_hash)
        status = tx.get("status", "unknown")
        if status == "final":
            # Wait for finality info via RPC (may already be present)
            final = wait_for_finality(rpc, tx_hash)
            block = final.get("blockHeight", "?")
            text = f"Tx `{tx_hash}` is *final* in block `{block}`"
        else:
            text = f"Tx `{tx_hash}` status: `{status}`"
    except Exception as exc:
        logger.exception("Transaction query failed")
        text = "❌ node not reachable or invalid hash"
    await update.message.reply_markdown_v2(text)

# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------
async def main() -> None:
    app = ApplicationBuilder().token(TOKEN).build()

    # Register commands
    app.add_handler(CommandHandler("block", block_cmd))
    app.add_handler(CommandHandler("balance", balance_cmd))
    app.add_handler(CommandHandler("tx", tx_cmd))

    # Set bot command list for UI convenience
    await app.bot.set_my_commands(
        [
            BotCommand("block", "Show latest block"),
            BotCommand("balance", "Get address balance"),
            BotCommand("tx", "Get transaction status"),
        ]
    )

    logger.info("Starting Telegram bot")
    await app.run_polling()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logger.info("Bot stopped")
