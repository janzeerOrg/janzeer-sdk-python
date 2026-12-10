# Pi ticker: the latest block on a small screen

A Raspberry Pi next to a small display, showing each new Janzeer block as it becomes final:
height, the first characters of the hash, the transaction count and the seconds since the
previous block.

![The frame the SSD1306 renderer draws for one block](frame-preview.png)

*(That is the frame rendered by the drawing code itself, scaled up. A photo of the real
display will be added by whoever runs it on hardware.)*

## Outputs

Both outputs sit behind one small interface (`Renderer` in `ticker.py`):

- **Terminal** (default): prints one line per block. No hardware needed.
- **SSD1306 OLED**: a 128x64 I2C OLED module (the common 0.96" one), drawn by
  `display_ssd1306.py` with Pillow and pushed over I2C. This is the one real display this
  example supports.

## Setup on the Pi

```bash
sudo raspi-config        # Interface Options -> I2C -> Enable, then reboot
git clone https://github.com/janzeerOrg/janzeer-sdk-python
cd janzeer-sdk-python/examples/pi_ticker
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
```

The display library (`adafruit-circuitpython-ssd1306`, Blinka, Pillow) is a dependency of
this example only, not of the SDK; the terminal renderer does not need it.

### Wiring (SSD1306, I2C)

| OLED pin | Pi pin | Signal  |
|----------|--------|---------|
| VCC      | pin 1  | 3V3     |
| GND      | pin 6  | GND     |
| SDA      | pin 3  | GPIO 2  |
| SCL      | pin 5  | GPIO 3  |

Default I2C address `0x3C`. Check the module shows up with `i2cdetect -y 1`.

## Run

```bash
python ticker.py                      # terminal renderer, mainnet
python ticker.py --display ssd1306    # the OLED
python ticker.py --max-blocks 3       # stop after 3 blocks (handy for a first test)
```

Configuration, as in the other examples, is by environment:

- `JANZEER_WS_URL`: WebSocket endpoint. Default: `JANZEER_NODE_URL`.
- `JANZEER_NODE_URL`: node to derive the WebSocket endpoint from.
  Default: `https://explorer.janzeer.org` (the public mainnet node), so a plain
  `python ticker.py` works against mainnet. Point either variable at your own node to use
  that instead, for example `JANZEER_NODE_URL=http://localhost:7019` for a local node.

`--hash-chars N` changes how many hash characters are shown (default 10).

The ticker never exits on a network error. A failed first connect is retried with backoff;
once connected, the SDK's WebSocket client reconnects and re-issues the subscription by
itself, and the display shows the connection state while that happens. Ctrl-C stops it.

## Run it at boot (systemd)

`/etc/systemd/system/janzeer-ticker.service`:

```ini
[Unit]
Description=Janzeer latest-block ticker
After=network-online.target
Wants=network-online.target

[Service]
User=pi
WorkingDirectory=/home/pi/janzeer-sdk-python/examples/pi_ticker
ExecStart=/home/pi/janzeer-sdk-python/examples/pi_ticker/.venv/bin/python ticker.py --display ssd1306
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl enable --now janzeer-ticker
journalctl -u janzeer-ticker -f
```

## Files

- `ticker.py`: subscription, reconnect loop, terminal renderer. Imports no display library.
- `display_ssd1306.py`: the SSD1306 renderer; the only file that imports one.
- `requirements.txt`: this example's dependencies.
- `frame-preview.png`: a frame rendered by `display_ssd1306.draw_frame()`.
