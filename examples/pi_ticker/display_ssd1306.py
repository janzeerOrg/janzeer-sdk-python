"""SSD1306 128x64. The only file here that imports a display library.

Wiring is in the README: VCC to pin 1 (3V3), GND to pin 6, SDA to pin 3 (GPIO2), SCL to pin 5 (GPIO3),
address 0x3C. ``luma.oled`` and ``smbus2`` are dependencies of this example only.

``serial_kind="noop"`` swaps the I2C bus for luma's ``noop`` serial: the device
still lays the frame out at 128x64 and the renderer still draws it, so the exact
bytes a panel would receive can be produced, and saved with ``frames_dir``, on a
machine with no display. That is how ``frames/`` and ``demo.gif`` were made.
"""

from __future__ import annotations

import os
from pathlib import Path

from luma.core.interface.serial import i2c, noop  # type: ignore[import-untyped]
from luma.oled.device import ssd1306  # type: ignore[import-untyped]
from PIL import Image, ImageDraw


class Ssd1306Renderer:
    """Draws the same five lines on the panel that the terminal prints."""

    def __init__(
        self,
        port: int = 1,
        address: int = 0x3C,
        serial_kind: str = "i2c",
        frames_dir: str | None = None,
    ) -> None:
        if serial_kind == "noop":
            serial = noop()
        else:
            serial = i2c(port=port, address=address)
        self._device = ssd1306(serial)
        self._frames = Path(frames_dir) if frames_dir else None
        if self._frames:
            self._frames.mkdir(parents=True, exist_ok=True)
        self._seq = 0

    def _draw(self, lines: list[str], tag: int) -> None:
        """Build the frame at panel size, hand it to the device, then keep it.

        The frame is drawn here rather than through ``luma.core.render.canvas``
        only so that the very image passed to ``display`` is also the one saved
        to ``frames_dir``; the drawn and the captured pixels cannot drift apart.
        """
        image = Image.new(self._device.mode, self._device.size)
        draw = ImageDraw.Draw(image)
        for i, line in enumerate(lines):
            draw.text((0, i * 12), line, fill="white")
        self._device.display(image)
        if self._frames:
            self._seq += 1
            image.save(os.path.join(self._frames, f"{self._seq:03d}-{tag}.png"))

    def show(self, height: int, hash_prefix: str, txs: int, since: float | None) -> None:
        gap = "+-" if since is None else f"+{since:.1f}s"
        self._draw(["JANZEER", f"#{height}", hash_prefix, f"txs {txs}", gap], height)

    def show_state(self, text: str) -> None:
        self._draw([text[:16]], 0)

    def close(self) -> None:
        self._device.cleanup()
