# Janzeer Telegram Bot

A read-only Telegram bot for Janzeer network information.

## Setup
1. Create a bot with BotFather on Telegram.
2. Set BOT_TOKEN environment variable:
   export BOT_TOKEN=...
3. Install dependencies:
   pip install -r requirements.txt
4. Run:
   python3 bot.py

## Systemd unit example
[Unit]
Description=Janzeer Telegram Bot
After=network.target

[Service]
User=opc
WorkingDirectory=/home/opc/projects/janzeer-bounty/janzeer-sdk-python/examples/telegram_bot
Environment=BOT_TOKEN=your_token_here
ExecStart=/usr/bin/python3 bot.py
Restart=always

[Install]
WantedBy=multi-user.target
