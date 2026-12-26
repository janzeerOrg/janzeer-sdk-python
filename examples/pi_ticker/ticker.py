"""Latest-block ticker for a Raspberry Pi with a small display.

Shows each block as it becomes final: height, the first characters of the hash, the transaction count and the
seconds since the previous block. Two outputs behind one small interface (``Renderer``): the terminal (default,
no hardware needed) and an SSD1306 I2C OLED (``--display ssd1306``; wiring in README.md). The display library is
a dependency of this example only, not of the SDK.

Reads ``JANZEER_NODE_URL`` / ``JANZEER_WS_URL`` like the other examples (default: the public mainnet node). The
SDK reconnects and resubscribes on a dropped socket; this script also retries the initial connect, so a network
error never ends the process. Stop it with Ctrl-C.
"""

from __future__ import annotations

import argparse
import asyncio
import importlib
import os
import time
from dataclasses import dataclass
from typing import Any, Protocol, cast

from janzeer import JanzeerRpcWs, NetworkError

DEFAULT_NODE_URL = "https://explorer.janzeer.org"
HASH_CHARS = 12
CONNECT_RETRY_DELAY = 5.0


@dataclass(frozen=True)
class BlockView:
    """What every renderer shows for one block."""

    height: int
    hash_prefix: str
    txs: int
    gap: float | None  # seconds since the previous block; None for the first one shown

    def line(self) -> str:
        gap = "(first block)" if self.gap is None else f"+{self.gap:.1f} s"
        return f"block {self.height}  {self.hash_prefix}...  txs {self.txs}  {gap}"


class Renderer(Protocol):
    """The one small interface both outputs implement."""

    def show(self, view: BlockView) -> None: ...

    def status(self, text: str) -> None: ...

    def close(self) -> None: ...


class TerminalRenderer:
    """One line per block on stdout; no hardware needed."""

    def show(self, view: BlockView) -> None:
        print(view.line(), flush=True)

    def status(self, text: str) -> None:
        print(text, flush=True)

    def close(self) -> None:
        pass


class TickerState:
    """Builds BlockViews, remembering the previous block for the gap.

    The gap comes from the blocks' own millisecond timestamps when both carry one — that stays truthful when a
    reconnect replays a burst of missed blocks — and from the arrival time otherwise.
    """

    def __init__(self) -> None:
        self._prev_ts: int | None = None
        self._prev_arrival: float | None = None

    def update(self, block: dict[str, Any], now: float) -> BlockView:
        ts = block.get("timestamp")
        ts = ts if isinstance(ts, int) else None
        gap: float | None
        if ts is not None and self._prev_ts is not None:
            gap = max(0.0, (ts - self._prev_ts) / 1000.0)
        elif self._prev_arrival is not None:
            gap = now - self._prev_arrival
        else:
            gap = None
        self._prev_ts, self._prev_arrival = ts, now
        return BlockView(int(block["height"]), str(block["hash"])[:HASH_CHARS], int(block["transactionsCount"]), gap)


def make_renderer(name: str) -> Renderer:
    if name == "terminal":
        return TerminalRenderer()
    if name == "ssd1306":
        try:
            module = importlib.import_module("display_ssd1306")
        except ImportError as e:
            raise SystemExit(f"the SSD1306 renderer needs the display library: pip install -r requirements.txt ({e})") from e
        return cast(Renderer, module.Ssd1306Renderer())
    raise SystemExit(f"unknown display {name!r}")


async def run(url: str, renderer: Renderer) -> None:
    """Connect, subscribe and render forever; a network error only pauses the ticker."""
    state = TickerState()

    def on_block(block: dict[str, Any]) -> None:
        renderer.show(state.update(block, time.monotonic()))

    def on_event(event: dict[str, Any]) -> None:
        if event["type"] == "close" and event["will_reconnect"]:
            renderer.status("connection lost, reconnecting...")
        elif event["type"] == "resubscribed":
            renderer.status("reconnected")

    while True:
        renderer.status(f"connecting to {url}")
        try:
            async with await JanzeerRpcWs.connect(url, on_event=on_event) as ws:
                await ws.subscribe_new_blocks(on_block)
                renderer.status("subscribed, waiting for blocks")
                await asyncio.Event().wait()  # the SDK reconnects underneath; only Ctrl-C ends this
        except NetworkError as e:
            renderer.status(f"{e} - retrying in {CONNECT_RETRY_DELAY:g} s")
            await asyncio.sleep(CONNECT_RETRY_DELAY)


def main() -> None:
    parser = argparse.ArgumentParser(description="Show each new Janzeer block on the terminal or an SSD1306 OLED.")
    parser.add_argument("--display", choices=("terminal", "ssd1306"), default="terminal", help="output device (default: terminal)")
    args = parser.parse_args()
    node = os.environ.get("JANZEER_NODE_URL", DEFAULT_NODE_URL)
    url = os.environ.get("JANZEER_WS_URL", node)
    renderer = make_renderer(args.display)
    try:
        asyncio.run(run(url, renderer))
    except KeyboardInterrupt:
        pass
    finally:
        renderer.close()


if __name__ == "__main__":
    main()
