"""Read-only Telegram bot for the Janzeer mainnet.

Commands:
    /block              latest block: height, hash, transaction count, age
    /balance <address>  JNZ balance of an address
    /tx <hash>          transaction status, and its block when final

The bot holds no key and sends no transaction. It only reads from the node
through the SDK's asyncio JSON-RPC client. The bot token comes from the
TELEGRAM_BOT_TOKEN environment variable; the node URL can be overridden
with JANZEER_NODE_URL (default: the public mainnet node).
"""

from __future__ import annotations

import logging
import os
import re
import time
from typing import Any, cast

from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

from janzeer import AsyncJanzeerRpc, NetworkError, format_jnz, is_valid_address, normalize_address

DEFAULT_NODE_URL = "https://explorer.janzeer.org"
NODE_NOT_REACHABLE = "node not reachable"
_HASH_RE = re.compile(r"^[0-9a-f]{64}$")

logging.basicConfig(format="%(asctime)s %(name)s %(levelname)s %(message)s", level=logging.INFO)
logger = logging.getLogger(__name__)


def normalize_tx_hash(text: str) -> str | None:
    """Canonical transaction hash (lowercase, no 0x), or None when malformed.

    The node keys transactions by the bare lowercase hash, so a 0x prefix or
    uppercase letters must be stripped before the lookup, or a final
    transaction would be reported as unknown.
    """
    candidate = text.strip().lower()
    if candidate.startswith("0x"):
        candidate = candidate[2:]
    return candidate if _HASH_RE.match(candidate) else None


def format_age(timestamp_ms: int, now_ms: int | None = None) -> str:
    """Block age as a short human string, for example "12 s ago"."""
    now = int(time.time() * 1000) if now_ms is None else now_ms
    seconds = max(0, (now - timestamp_ms) // 1000)
    if seconds < 60:
        return f"{seconds} s ago"
    minutes, seconds = divmod(seconds, 60)
    if minutes < 60:
        return f"{minutes} min {seconds} s ago"
    hours, minutes = divmod(minutes, 60)
    return f"{hours} h {minutes} min ago"


async def block_text(rpc: AsyncJanzeerRpc) -> str:
    """Reply text for /block."""
    try:
        block: dict[str, Any] = await rpc.get_tip()
    except NetworkError:
        return NODE_NOT_REACHABLE
    return (
        f"Block {block['height']}\n"
        f"Hash: {block['hash']}\n"
        f"Transactions: {block['transactionsCount']}\n"
        f"Age: {format_age(int(block['timestamp']))}"
    )


async def balance_text(rpc: AsyncJanzeerRpc, address: str | None) -> str:
    """Reply text for /balance <address>."""
    if not address:
        return "Usage: /balance <address>"
    if not is_valid_address(address):
        return "That is not a valid Janzeer address."
    canonical = normalize_address(address)
    try:
        balance = await rpc.get_balance(canonical)
    except NetworkError:
        return NODE_NOT_REACHABLE
    return f"Balance of {canonical}: {format_jnz(balance)}"


async def tx_text(rpc: AsyncJanzeerRpc, raw_hash: str | None) -> str:
    """Reply text for /tx <hash>; the hash may carry a 0x prefix."""
    if not raw_hash:
        return "Usage: /tx <hash>"
    tx_hash = normalize_tx_hash(raw_hash)
    if tx_hash is None:
        return "That is not a valid transaction hash."
    try:
        tx: dict[str, Any] = await rpc.get_transaction_by_hash(tx_hash)
    except NetworkError:
        return NODE_NOT_REACHABLE
    status = str(tx.get("status", "UNKNOWN"))
    lines = [f"Transaction {tx_hash}", f"Status: {status}"]
    if status == "FINAL" and tx.get("blockHeight") is not None:
        lines.append(f"Block: {tx['blockHeight']}")
        if tx.get("blockHash"):
            lines.append(f"Block hash: {tx['blockHash']}")
    return "\n".join(lines)


def _rpc(context: ContextTypes.DEFAULT_TYPE) -> AsyncJanzeerRpc:
    return cast(AsyncJanzeerRpc, context.application.bot_data["rpc"])


async def _reply(update: Update, text: str) -> None:
    if update.message is not None:
        await update.message.reply_text(text)


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _reply(
        update,
        "Read-only Janzeer mainnet bot.\n"
        "/block - latest block\n"
        "/balance <address> - JNZ balance\n"
        "/tx <hash> - transaction status",
    )


async def block_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _reply(update, await block_text(_rpc(context)))


async def balance_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    address = context.args[0] if context.args else None
    await _reply(update, await balance_text(_rpc(context), address))


async def tx_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    raw_hash = context.args[0] if context.args else None
    await _reply(update, await tx_text(_rpc(context), raw_hash))


async def on_error(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Log handler errors and keep polling; a bad update must not kill the bot."""
    logger.error("error while handling an update", exc_info=context.error)


async def _close_rpc(application: Application[Any, Any, Any, Any, Any, Any]) -> None:
    rpc = cast(AsyncJanzeerRpc, application.bot_data["rpc"])
    await rpc.aclose()


def main() -> None:
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        raise SystemExit("Set TELEGRAM_BOT_TOKEN to the token BotFather gave you.")
    node_url = os.environ.get("JANZEER_NODE_URL", DEFAULT_NODE_URL).strip() or DEFAULT_NODE_URL

    application = Application.builder().token(token).post_shutdown(_close_rpc).build()
    application.bot_data["rpc"] = AsyncJanzeerRpc(node_url)
    application.add_handler(CommandHandler("start", start_command))
    application.add_handler(CommandHandler("help", start_command))
    application.add_handler(CommandHandler("block", block_command))
    application.add_handler(CommandHandler("balance", balance_command))
    application.add_handler(CommandHandler("tx", tx_command))
    application.add_error_handler(on_error)

    logger.info("polling Telegram, reading Janzeer mainnet from %s", node_url)
    application.run_polling()


if __name__ == "__main__":
    main()
