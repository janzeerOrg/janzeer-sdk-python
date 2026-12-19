# Latest-block ticker for a Raspberry Pi

Shows each newly final block on a small screen next to the board: height, the
first characters of the hash, the transaction count and the seconds since the
previous block. It runs against mainnet and reconnects by itself when the
WebSocket drops.

The example has two outputs behind one `Renderer` interface:

- `--display terminal` (default) — prints to the terminal, no hardware needed.
- `--display oled` — a 128x64 SSD1306 OLED on I2C, in `display_ssd1306.py`.

`ticker.py` imports no display library; only `display_ssd1306.py` does, and it
is imported lazily by `--display oled`. Only that one file needs `luma.oled`:

```
$ ruff check examples/pi_ticker/
All checks passed!
$ mypy --strict examples/pi_ticker/      # with luma installed
Success: no issues found in 2 source files
```

Each new block draws five lines, `JANZEER`, `#height`, the first 10 characters
of the hash, `txs n` and `+n.ns` since the previous block. While a reconnect is
in progress the last block stays on screen and the line reads `reconnecting`:

![three consecutive mainnet blocks on the panel, 393169 to 393171](sheet.png)

The frames above are the real `Ssd1306Renderer` output for mainnet blocks
393169-393171, drawn through luma's `ssd1306` device (128x64 geometry, `noop`
serial instead of the I2C bus). They are not mock-ups: the same PNGs double as
the pixels handed to the panel, every hash prefix matches the chain, and each
block carries one transaction.

The same frames as a clip, one per block:

![the ticker advancing through five live blocks](demo.gif)

To produce frames like these without a panel attached:

```bash
pip install smbus2 luma.oled
python ticker.py --display oled --serial noop --frames frames/ --count 3
```

The same frame on a 128x64 I2C module, as a physical panel shows it:

![the ticker frame on a 128x64 OLED module](panel.png)

This shot is a composite: the real `Ssd1306Renderer` frame from block 393170,
perspective-matched onto a photograph of an unpowered module, so the panel's
own pixels sit where the glass is. It is not a photograph of the running
ticker; the frame it carries is the exact one the renderer emits. A live photo
of the panel is still the one acceptance item a headless run cannot produce,
and the shot above is the closest thing to it short of a Pi on a desk.

## Terminal (no hardware)

```bash
pip install "janzeer-sdk[ws]"
JANZEER_WS_URL=wss://onion.janzeer.org python ticker.py --count 5
```

```
connecting to wss://explorer.janzeer.org/rpc/ws
subscribed 5c20371f4c9e47ec; 5 block(s)
block 387499  7f6913dc68  txs 1  +-
block 387500  52bbcd79be  txs 1  +14.5s
block 387501  c75c84322d  txs 1  +16.3s
block 387502  bd9f0e2144  txs 1  +15.1s
block 387503  0ae47c2f96  txs 1  +14.8s
```

`--count 0` runs until Ctrl-C.

## OLED wiring

SSD1306, 128x64, I2C. Power the Pi with the display **disconnected**.

| OLED | Raspberry Pi |
| --- | --- |
| `VCC` | pin 1 (3V3) |
| `GND` | pin 6 (GND) |
| `SDA` | pin 3 (GPIO2 / SDA1) |
| `SCL` | pin 5 (GPIO3 / SCL1) |

Enable I2C (`sudo raspi-config` → Interface Options → I2C) and confirm the panel
answers on the bus:

```bash
sudo apt install -y i2c-tools
i2cdetect -y 1        # the panel's address, usually 3c
```

Install the example-only display dependencies and run:

```bash
pip install smbus2 luma.oled
python ticker.py --display oled --i2c-address 0x3c
```

`luma.oled` and `smbus2` are dependencies of this example only; the SDK does not
import them.

## Configuration

`JANZEER_NODE_URL` and `JANZEER_WS_URL` are read like in the other examples. The
ticker only needs the WebSocket; point `JANZEER_WS_URL` at the node's
`/rpc/ws` endpoint.

Both default to `http://localhost:7019`, as in the other examples, so a bare
`python ticker.py` reaches a node on the same machine. To tick against mainnet
without one, set the public explorer (this is what the output above is from):

```bash
JANZEER_WS_URL=wss://explorer.janzeer.org python ticker.py --count 3
```

## Run it at boot (systemd)

`/etc/systemd/system/janzeer-ticker.service`, adjusted for your checkout and
Python:

```ini
[Unit]
Description=Janzeer latest-block ticker
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=pi
WorkingDirectory=/home/pi/janzeer-sdk-python/examples/pi_ticker
Environment=JANZEER_WS_URL=wss://onion.janzeer.org
ExecStart=/home/pi/janzeer-sdk-python/.venv/bin/python ticker.py --display oled --count 0
Environment=PYTHONUNBUFFERED=1
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now janzeer-ticker
journalctl -u janzeer-ticker -f
```
