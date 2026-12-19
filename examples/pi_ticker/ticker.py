"""A "latest block" ticker for a Raspberry Pi: prints each new final block on a
small screen, or on the terminal when no screen is attached.

Height, a short hash prefix, the transaction count and the seconds since the
previous block are laid out through one ``Renderer`` interface. Two backends
exist: ``TerminalRenderer`` (default, no hardware) and ``Ssd1306Renderer``
(128x64 I2C OLED, wiring in the README) from ``display_ssd1306``.

``JANZEER_NODE_URL`` / ``JANZEER_WS_URL`` are read like in the other examples;
the client reconnects on its own, so a dropped socket is not fatal. The renderer
is told about the connection state through ``show_state`` and keeps the last
block on screen while a reconnect is in progress.
"""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
import time
from typing import Any, Protocol

from janzeer import JanzeerRpcWs, NetworkError

NODE = os.environ.get("JANZEER_NODE_URL", "http://localhost:7019")
WS = os.environ.get("JANZEER_WS_URL", NODE)


class Renderer(Protocol):
    def show(self, height: int, hash_prefix: str, txs: int, since: float | None) -> None:
        """Draw one block. ``since`` is seconds since the previous block, or None for the first."""

    def show_state(self, text: str) -> None:
        """Draw a one-line status instead of a block, for connection problems."""

    def close(self) -> None: ...


class TerminalRenderer:
    def show(self, height: int, hash_prefix: str, txs: int, since: float | None) -> None:
        gap = "+-" if since is None else f"+{since:.1f}s"
        print(f"block {height}  {hash_prefix}  txs {txs}  {gap}", flush=True)

    def show_state(self, text: str) -> None:
        print(text, flush=True)

    def close(self) -> None:
        pass


def build_renderer(name: str, port: int, address: int, serial: str, frames: str | None) -> Renderer:
    if name == "oled":
        from display_ssd1306 import Ssd1306Renderer

        return Ssd1306Renderer(port, address, serial_kind=serial, frames_dir=frames)
    return TerminalRenderer()


def short_hash(block: dict[str, Any]) -> str:
    h = str(block.get("hash") or "")
    return h[:10] if h else "?"


async def run(renderer: Renderer, count: int | None) -> None:
    seen = 0
    last: float | None = None
    done: asyncio.Future[None] = asyncio.get_running_loop().create_future()

    def on_block(block: dict[str, Any]) -> None:
        nonlocal seen, last
        now = time.monotonic()
        since = None if last is None else now - last
        last = now
        renderer.show(int(block.get("height", 0)), short_hash(block), int(block.get("transactionsCount", 0)), since)
        seen += 1
        if count is not None and seen >= count and not done.done():
            done.set_result(None)

    stopping = False

    def on_event(event: dict[str, Any]) -> None:
        if event.get("type") != "close" or stopping:
            return
        renderer.show_state("reconnecting" if event.get("will_reconnect") else "socket closed")

    delay = 1.0
    while not done.done():
        print(f"connecting to {WS}", flush=True)
        try:
            ws = await JanzeerRpcWs.connect(WS, on_event=on_event)
        except NetworkError as e:
            renderer.show_state(f"retrying in {delay:.0f}s")
            print(f"{e}; retrying in {delay:.0f}s", flush=True)
            await asyncio.sleep(delay)
            delay = min(delay * 2, 30.0)
            continue
        delay = 1.0
        stopping = False
        async with ws:
            sub = await ws.subscribe_new_blocks(on_block)
            print(f"subscribed {sub.id}; {'watching forever' if count is None else f'{count} block(s)'}", flush=True)
            try:
                await done
            finally:
                stopping = True
                await sub.unsubscribe()


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--display", choices=("terminal", "oled"), default="terminal", help="where to draw (default: terminal, no hardware needed)")
    p.add_argument("--count", type=int, default=3, help="stop after N blocks, 0 to run forever (default: 3)")
    p.add_argument("--i2c-port", type=int, default=1)
    p.add_argument("--i2c-address", type=lambda v: int(v, 0), default=0x3C)
    p.add_argument(
        "--serial",
        choices=("i2c", "noop"),
        default="i2c",
        help="'noop' drops the bus so the panel frames can be produced without hardware (default: i2c)",
    )
    p.add_argument(
        "--frames",
        metavar="DIR",
        help="with --display oled, save every frame the panel is handed as a PNG in DIR",
    )
    a = p.parse_args()

    try:
        renderer = build_renderer(a.display, a.i2c_port, a.i2c_address, a.serial, a.frames)
    except ImportError as e:
        print(f"the SSD1306 backend needs luma.oled and smbus2: {e}", file=sys.stderr)
        return 2

    count = None if a.count == 0 else a.count
    try:
        asyncio.run(run(renderer, count))
    except KeyboardInterrupt:
        return 130
    finally:
        renderer.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
