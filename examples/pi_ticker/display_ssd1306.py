"""SSD1306 I2C OLED renderer for the Pi ticker (128x64, the common 0.96" module).

This is the only file of the example that imports a display library. The hardware imports
(``board``, ``busio``, ``adafruit_ssd1306``) happen inside ``Ssd1306Renderer.__init__``, so
``draw_frame()`` - the exact drawing the hardware path uses - can be imported and tested with
Pillow alone, on any machine.

Wiring (I2C, see README.md): VCC -> pin 1 (3V3), GND -> pin 6, SDA -> pin 3 (GPIO 2),
SCL -> pin 5 (GPIO 3). Default I2C address 0x3C.
"""

from typing import Protocol

from PIL import Image, ImageDraw, ImageFont


class BlockLike(Protocol):
    """Structural match for ticker.BlockView (avoids importing ticker, which is __main__)."""

    def lines(self) -> list[str]:
        ...

WIDTH = 128
HEIGHT = 64


def draw_frame(lines: list[str], status: str = "") -> Image.Image:
    """Render the ticker lines to a 1-bit 128x64 frame, exactly as pushed to the OLED."""
    image = Image.new("1", (WIDTH, HEIGHT))
    draw = ImageDraw.Draw(image)
    try:
        font = ImageFont.truetype("DejaVuSans.ttf", 12)
        small = ImageFont.truetype("DejaVuSans.ttf", 9)
    except OSError:  # no DejaVu on this system: fall back to the built-in font
        font = ImageFont.load_default()
        small = font
    y = 4
    for i, line in enumerate(lines):
        draw.text((2, y), line, font=font, fill=255)
        y += 13 if i == 0 else 12
    if status:
        draw.text((2, HEIGHT - 11), status[:24], font=small, fill=255)
    return image


class Ssd1306Renderer:
    """Renderer protocol implementation that pushes frames to a real SSD1306 over I2C."""

    def __init__(self, address: int = 0x3C) -> None:
        import adafruit_ssd1306
        import board
        import busio

        i2c = busio.I2C(board.SCL, board.SDA)
        self._display = adafruit_ssd1306.SSD1306_I2C(WIDTH, HEIGHT, i2c, addr=address)
        self._display.fill(0)
        self._display.show()
        self._status = ""

    def _push(self, lines: list[str]) -> None:
        self._display.image(draw_frame(lines, self._status))
        self._display.show()

    def show(self, view: BlockLike) -> None:
        self._push(view.lines())

    def show_status(self, text: str) -> None:
        self._status = text
        self._push(["JANZEER", "ticker", "", ""])
