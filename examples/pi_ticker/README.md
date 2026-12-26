# Raspberry Pi latest-block ticker

A small screen next to a Raspberry Pi that shows every Janzeer block as it
becomes final: the height, the first characters of the hash, the transaction
count and the seconds since the previous block.

Two outputs behind one small interface (`Renderer` in `ticker.py`):

| `--display` | Output |
| --- | --- |
| `terminal` (default) | One line per block on stdout; no hardware needed |
| `ssd1306` | A 128x64 SSD1306 I2C OLED, driven by [luma.oled](https://luma-oled.readthedocs.io/) |

The display library is a dependency of this example only, not of the SDK.
`ticker.py` imports it only when `--display ssd1306` is given, so the terminal
renderer runs on a plain `janzeer-sdk[ws]` install, and `ruff check ticker.py`
and `mypy --strict ticker.py` stay clean without luma installed.

## 1. Run it (terminal, mainnet)

Python 3.10 or newer:

```bash
cd examples/pi_ticker
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
python ticker.py
```

Each block prints one line, for example:

```
connecting to https://explorer.janzeer.org
subscribed, waiting for blocks
block 1234567  000000a1b2c3...  txs 3  (first block)
block 1234568  000000d4e5f6...  txs 0  +10.0 s
```

By default the ticker reads the public mainnet node
`https://explorer.janzeer.org`. Like the other examples it honours:

```bash
export JANZEER_NODE_URL="https://your-node.example"   # node origin
export JANZEER_WS_URL="wss://your-node.example"       # overrides the socket URL only
```

The gap is computed from the blocks' own timestamps, so it stays truthful even
when a reconnect replays a burst of missed blocks.

## 2. The real display: SSD1306 I2C OLED

The display this example ships a renderer for is a **128x64 SSD1306 OLED**
(the common 0.96" blue/white I2C module), at address `0x3C` on I2C bus 1.
Wiring to the Pi's GPIO header — four wires, no resistors:

| OLED pin | Raspberry Pi pin |
| --- | --- |
| VCC | 3V3 (physical pin 1) |
| GND | GND (physical pin 6) |
| SDA | GPIO 2 / SDA1 (physical pin 3) |
| SCL | GPIO 3 / SCL1 (physical pin 5) |

Enable the Pi's I2C controller once with
`sudo raspi-config` → *Interface Options* → *I2C*, then reboot and check the
panel answers:

```bash
sudo apt install -y i2c-tools
i2cdetect -y 1        # a cell at 3c is the OLED
```

Then run the ticker on it:

```bash
python ticker.py --display ssd1306
```

The panel shows four lines: `JANZEER #<height>`, the hash prefix, `txs <n>`
and the gap (or a status message while connecting). On exit the screen is
cleared. A different panel (e-ink, LED matrix) only needs a new class with
`show` / `status` / `close` next to `Ssd1306Renderer`.

## 3. Reconnect behaviour

The ticker never exits on a network error. If the node is unreachable at
startup it retries every 5 seconds; if the socket drops later, the SDK
reconnects with exponential backoff (1 s up to 30 s) and resubscribes from the
last height it showed, so no block is skipped or shown twice. The display
says `connection lost, reconnecting...` and then `reconnected`. Only Ctrl-C
(or `systemctl stop`) ends the process.

## 4. Run it under systemd

Save this as `/etc/systemd/system/janzeer-pi-ticker.service`, replacing the
user and paths with your own (drop `--display ssd1306` for the terminal
renderer):

```ini
[Unit]
Description=Janzeer latest-block ticker (SSD1306 OLED)
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=pi
WorkingDirectory=/home/pi/pi_ticker
Environment=JANZEER_NODE_URL=https://explorer.janzeer.org
ExecStart=/home/pi/pi_ticker/.venv/bin/python ticker.py --display ssd1306
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
```

Then:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now janzeer-pi-ticker
journalctl -u janzeer-pi-ticker -f
```

The unit needs no credentials: the ticker holds no key and only reads from
the node. The `pi` user must be in the `i2c` group (the default on Raspberry
Pi OS) to open `/dev/i2c-1`.