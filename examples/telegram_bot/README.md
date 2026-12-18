# Telegram bot example

A read-only Telegram bot for the Janzeer mainnet, built on the SDK's asyncio
JSON-RPC client (`AsyncJanzeerRpc`) and
[python-telegram-bot](https://docs.python-telegram-bot.org/). The bot library
is a dependency of this example only, not of the SDK.

Commands:

| Command | Answer |
| --- | --- |
| `/block` | Latest block: height, hash, transaction count and age |
| `/balance <address>` | JNZ balance, after validating the address with the SDK |
| `/tx <hash>` | Transaction status, and its block when final. The hash is accepted with or without `0x` |

The bot holds no key and sends no transaction. When the node cannot be
reached it answers `node not reachable` and keeps running.

## 1. Create the bot with BotFather

1. Open Telegram and start a chat with
   [@BotFather](https://t.me/BotFather).
2. Send `/newbot`.
3. Pick a display name, for example `Janzeer Explorer`.
4. Pick a username ending in `bot`, for example `janzeer_explorer_bot`.
   Usernames are unique across Telegram, so try another one if it is taken.
5. BotFather replies with an HTTP API token. Keep it secret: anyone holding
   it can control the bot. Never commit it to a repository or paste it into
   a chat, an issue or a pull request.

## 2. Run it

Python 3.10 or newer:

```bash
cd examples/telegram_bot
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
export TELEGRAM_BOT_TOKEN="<the token from BotFather>"
python bot.py
```

Then open your bot in Telegram and send `/block`, `/balance <address>` and
`/tx <hash>`.

By default the bot reads the public mainnet node
`https://explorer.janzeer.org`. Point it at another node with:

```bash
export JANZEER_NODE_URL="https://your-node.example"
```

## 3. Run it under systemd

Save this as `/etc/systemd/system/janzeer-telegram-bot.service`, replacing
the user, the paths and the token with your own:

```ini
[Unit]
Description=Janzeer Telegram bot (read-only)
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=janzeer
WorkingDirectory=/opt/janzeer-telegram-bot
Environment=TELEGRAM_BOT_TOKEN=replace-with-your-botfather-token
Environment=JANZEER_NODE_URL=https://explorer.janzeer.org
ExecStart=/opt/janzeer-telegram-bot/.venv/bin/python bot.py
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
```

Then:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now janzeer-telegram-bot
journalctl -u janzeer-telegram-bot -f
```

The unit file holds the token, so keep its permissions tight
(`sudo chmod 600 /etc/systemd/system/janzeer-telegram-bot.service`), or move
the token into a root-only `EnvironmentFile` instead.
