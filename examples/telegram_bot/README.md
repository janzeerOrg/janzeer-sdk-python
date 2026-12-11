# Janzeer Telegram Bot Example

A simple Telegram bot demonstrating how to use the Janzeer SDK to fetch block data, check balances, and track transactions.

## Setup

1. **Create a Bot**: Message [@BotFather](https://t.me/botfather) on Telegram to create a bot and get your API Token.
2. **Install Dependencies**:
   ```bash
   pip install "janzeer-sdk[ws]" python-telegram-bot
   ```
3. **Run the Bot**:
   ```bash
   export TELEGRAM_BOT_TOKEN="your_token_here"
   python bot.py
   ```

## Commands

- `/block`: Get details of the latest block.
- `/balance <address>`: Check the JNZ balance of an address.
- `/tx <hash>`: Check the status of a transaction.

## Systemd Service

To run the bot as a background service:

```ini
[Unit]
Description=Janzeer Telegram Bot
After=network.target

[Service]
User=youruser
WorkingDirectory=/path/to/examples/telegram_bot
Environment="TELEGRAM_BOT_TOKEN=your_token_here"
ExecStart=/usr/bin/python3 bot.py
Restart=always

[Install]
WantedBy=multi-user.target
```
