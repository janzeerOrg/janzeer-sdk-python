import os
import sys
from unittest import mock

# Ensure the repository root is on sys.path for imports
repo_root = os.path.abspath(os.path.join(__file__, "..", ".."))
if repo_root not in sys.path:
    sys.path.insert(0, repo_root)

from examples.telegram_bot import bot as telegram_bot


def test_block_command_success(monkeypatch):
    # Mock client.block_latest to return a deterministic block
    dummy_block = {
        "height": 12345,
        "hash": "0xdeadbeef",
        "timestamp": 1_600_000_000,
        "transactions": ["0x1", "0x2"],
    }
    monkeypatch.setattr(telegram_bot, "client", mock.Mock(block_latest=mock.Mock(return_value=dummy_block)))
    update = mock.Mock()
    update.message.reply_markdown_v2 = mock.AsyncMock()
    update.message.text = "/block"
    # Run handler
    asyncio = __import__("asyncio")
    asyncio.run(telegram_bot.block_cmd(update, None))
    # Verify reply contains expected fields
    reply_text = update.message.reply_markdown_v2.call_args[0][0]
    assert "Latest Block" in reply_text
    assert "12345" in reply_text
    assert "deadbeef" in reply_text


def test_balance_invalid_address(monkeypatch):
    update = mock.Mock()
    update.message.text = "/balance not_an_address"
    update.message.reply_markdown_v2 = mock.AsyncMock()
    # Force client to raise when called
    monkeypatch.setattr(telegram_bot, "client", mock.Mock())
    asyncio = __import__("asyncio")
    asyncio.run(telegram_bot.balance_cmd(update, None))
    reply = update.message.reply_markdown_v2.call_args[0][0]
    assert "invalid address" in reply.lower()


def test_tx_unknown_status(monkeypatch):
    dummy_tx = {"status": "pending"}
    monkeypatch.setattr(telegram_bot, "client", mock.Mock(tx=mock.Mock(return_value=dummy_tx)))
    update = mock.Mock()
    update.message.text = "/tx 0xabc123"
    update.message.reply_markdown_v2 = mock.AsyncMock()
    asyncio = __import__("asyncio")
    asyncio.run(telegram_bot.tx_cmd(update, None))
    reply = update.message.reply_markdown_v2.call_args[0][0]
    assert "pending" in reply.lower()
