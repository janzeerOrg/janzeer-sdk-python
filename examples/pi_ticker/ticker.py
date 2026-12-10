"""Latest-block ticker for a Raspberry Pi: show every new block as it becomes final.

Subscribes with ``JanzeerRpcWs.subscribe_new_blocks`` (see ``examples/06_watch_new_blocks.py``) and hands each
block to a renderer. The terminal renderer is the default and needs no hardware; the SSD1306 I2C OLED renderer
lives in ``display_ssd1306.py`` and is loaded only when ``--display ssd1306`` is passed, so this file never
imports a display library.

Like the other examples it reads ``JANZEER_NODE_URL`` / ``JANZEER_WS_URL``; both default to the public mainnet
node, so a plain ``python ticker.py`` ticks against mainnet. No account or credentials are needed.

The ticker never exits on a network error: a failed initial connect is retried with backoff here, and once
connected the SDK client reconnects and re-issues the subscription by itself (see ``janzeer.ws``). Ctrl-C is
the only way out.
"""

import argparse
import asyncio
import importlib
import os
import time
from dataclasses import dataclass
from typing import Any, Protocol, cast

from janzeer import JanzeerRpcWs
from janzeer.errors import NetworkError

NODE = os.environ.get("JANZEER_NODE_URL", "https://explorer.janzeer.org")
WS = os.environ.get("JANZEER_WS_URL", NODE)
RETRY_DELAY = 2.0  # seconds before the first connect retry; doubles up to RETRY_MAX
RETRY_MAX = 30.0


@dataclass(frozen=True)
class BlockView:
    """Everything a renderer shows for one block, already formatted for a small screen."""

    height: int
    hash_prefix: str
    tx_count: int
    since_prev_s: float | None  # seconds since the previous block; None for the first one seen

    def lines(self) -> list[str]:
        """The four display lines, shared by every renderer so all outputs show the same thing."""
        since = "-" if self.since_prev_s is None else f"+{self.since_prev_s:.1f}s"
        return ["JANZEER", f"Block {self.height:,}", self.hash_prefix, f"txs {self.tx_count}  {since}"]


class Renderer(Protocol):
    """One small interface behind which both outputs live."""

    def show(self, view: BlockView) -> None:
        """Show one new block."""
        ...

    def show_status(self, text: str) -> None:
        """Show a connection status line (connecting, reconnected, ...)."""
        ...


class TerminalRenderer:
    """Default renderer: prints each block to the terminal. No hardware needed."""

    def show(self, view: BlockView) -> None:
        print(" | ".join(view.lines()), flush=True)

    def show_status(self, text: str) -> None:
        print(f"[{text}]", flush=True)


def make_renderer(name: str) -> Renderer:
    if name == "terminal":
        return TerminalRenderer()
    # Imported lazily: the display library is a dependency of this example only, and ticker.py
    # must stay importable (and lint/type clean) on machines without it.
    module = importlib.import_module("display_ssd1306")
    return cast(Renderer, module.Ssd1306Renderer())


class Ticker:
    """Feeds BlockViews from the subscription to a renderer and counts blocks for --max-blocks."""

    def __init__(self, renderer: Renderer, hash_chars: int, max_blocks: int) -> None:
        self._renderer = renderer
        self._hash_chars = hash_chars
        self._max_blocks = max_blocks
        self._seen = 0
        self._last_at: float | None = None
        self.done: asyncio.Future[None] | None = None  # created inside run(), where a loop exists

    def on_event(self, event: dict[str, Any]) -> None:
        kind = event.get("type")
        if kind == "open":
            self._renderer.show_status("connected")
        elif kind == "close" and event.get("will_reconnect"):
            self._renderer.show_status("connection lost, reconnecting")
        elif kind == "resubscribed":
            self._renderer.show_status("reconnected")

    def on_block(self, block: dict[str, Any]) -> None:
        now = time.monotonic()
        since = None if self._last_at is None else now - self._last_at
        self._last_at = now
        view = BlockView(
            height=int(block["height"]),
            hash_prefix=str(block["hash"])[: self._hash_chars],
            tx_count=int(block["transactionsCount"]),
            since_prev_s=since,
        )
        self._renderer.show(view)
        self._seen += 1
        if self.done is not None and 0 < self._max_blocks <= self._seen and not self.done.done():
            self.done.set_result(None)


async def run(renderer: Renderer, hash_chars: int, max_blocks: int) -> None:
    ticker = Ticker(renderer, hash_chars, max_blocks)
    ticker.done = asyncio.get_running_loop().create_future()
    delay = RETRY_DELAY
    while True:
        try:
            renderer.show_status(f"connecting to {WS}")
            async with await JanzeerRpcWs.connect(WS, on_event=ticker.on_event) as ws:
                await ws.subscribe_new_blocks(ticker.on_block)
                delay = RETRY_DELAY
                # The socket stays open across reconnects (the client resubscribes), so this
                # wait ends only via --max-blocks or Ctrl-C.
                await ticker.done
                return
        except (NetworkError, OSError) as e:
            renderer.show_status(f"network error: {e}; retrying in {delay:.0f}s")
            await asyncio.sleep(delay)
            delay = min(delay * 2, RETRY_MAX)


def main() -> None:
    parser = argparse.ArgumentParser(description="Show each new Janzeer block on a terminal or a small display.")
    parser.add_argument("--display", choices=["terminal", "ssd1306"], default="terminal", help="output (default: terminal)")
    parser.add_argument("--hash-chars", type=int, default=10, help="hash characters to show (default: 10)")
    parser.add_argument("--max-blocks", type=int, default=0, help="exit after N blocks (default: 0 = run forever)")
    args = parser.parse_args()
    try:
        asyncio.run(run(make_renderer(args.display), args.hash_chars, args.max_blocks))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
