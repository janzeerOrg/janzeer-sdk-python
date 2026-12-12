# Telegram Bot Example

This example demonstrates a read‑only Telegram bot that can query the Janzeer blockchain using the **janzeer‑sdk**.

## Features

- `/block` – Returns the latest block (height, hash, transaction count, age).
- `/balance <address>` – Returns the JNZ balance of the supplied address after validation.
- `/tx <hash>` – Returns the status of a transaction and, when final, the block height.

The bot does **not** hold any private keys and never sends transactions.

## Setup

1. **Create a bot** with BotFather on Telegram and obtain the token.
2. Export the token as an environment variable:
   ```bash
   export TELEGRAM_BOT_TOKEN="<your‑bot‑token>"
   ```
3. (Optional) Override the node URLs if you want to use a custom node:
   ```bash
   export JANZEER_NODE_URL="https://onion.janzeer.org"
   export JANZEER_RPC_URL="https://onion.janzeer.org"
   ```
4. Install the example dependencies:
   ```bash
   pip install -r examples/telegram_bot/requirements.txt
   ```
5. Run the bot:
   ```bash
   python examples/telegram_bot/bot.py
   ```

## Systemd Service Example

```ini
[Unit]
Description=Janzeer Telegram Bot
After=network.target

[Service]
Environment="TELEGRAM_BOT_TOKEN=YOUR_TOKEN"
Environment="JANZEER_NODE_URL=https://onion.janzeer.org"
Environment="JANZEER_RPC_URL=https://onion.janzeer.org"
ExecStart=/usr/bin/python3 -m examples.telegram_bot.bot
Restart=on-failure
User=telegrambot
Group=telegrambot

[Install]
WantedBy=multi-user.target
```

Place the file in `/etc/systemd/system/janzeer-telegram-bot.service`, reload systemd and start the service:
```bash
sudo systemctl daemon-reload
sudo systemctl enable --now janzeer-telegram-bot.service
```

## Screenshot

*(Include a screenshot of the bot responding to each command in a real Telegram chat.)*
