"""SSD1306 I2C OLED renderer for ticker.py: 128x64 pixels at address 0x3C on I2C bus 1.

Wiring and Pi setup are in README.md. This is the only file that imports the display library (luma.oled); the
terminal renderer in ticker.py works without it.
"""

from __future__ import annotations

import textwrap
from typing import TYPE_CHECKING

from luma.core.interface.serial import i2c
from luma.core.render import canvas
from luma.oled.device import ssd1306

if TYPE_CHECKING:
    from ticker import BlockView

LINE_HEIGHT = 16
LINE_CHARS = 21


class Ssd1306Renderer:
    """Four 16-pixel lines: height, hash prefix, transaction count, gap (or a wrapped status message)."""

    def __init__(self, port: int = 1, address: int = 0x3C) -> None:
        self._device = ssd1306(i2c(port=port, address=address), width=128, height=64)

    def _draw(self, lines: list[str]) -> None:
        with canvas(self._device) as draw:
            for row, text in enumerate(lines[:4]):
                draw.text((0, row * LINE_HEIGHT), text, fill="white")

    def show(self, view: BlockView) -> None:
        gap = "first block" if view.gap is None else f"+{view.gap:.1f} s"
        self._draw([f"JANZEER #{view.height}", f"{view.hash_prefix}...", f"txs {view.txs}", gap])

    def status(self, text: str) -> None:
        self._draw(textwrap.wrap(text, LINE_CHARS) or [""])

    def close(self) -> None:
        self._device.clear()
