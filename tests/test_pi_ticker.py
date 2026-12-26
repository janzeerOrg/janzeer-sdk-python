"""The Pi ticker example: block views, renderers and the never-exit loop, against a local server (no hardware)."""

import asyncio
import contextlib
import importlib.util
import json
import socket
import sys
from pathlib import Path

import pytest
import websockets

TICKER_DIR = Path(__file__).resolve().parents[1] / "examples" / "pi_ticker"
_spec = importlib.util.spec_from_file_location("pi_ticker", TICKER_DIR / "ticker.py")
assert _spec is not None and _spec.loader is not None
ticker = importlib.util.module_from_spec(_spec)
sys.modules["pi_ticker"] = ticker
_spec.loader.exec_module(ticker)


def block(height, ts=None):
    b = {"height": height, "hash": f"{height:064x}", "transactionsCount": height % 5}
    if ts is not None:
        b["timestamp"] = ts
    return b


class RecordingRenderer:
    def __init__(self):
        self.views = []
        self.statuses = []

    def show(self, view):
        self.views.append(view)

    def status(self, text):
        self.statuses.append(text)

    def close(self):
        pass


async def wait_until(predicate):
    for _ in range(250):
        if predicate():
            return
        await asyncio.sleep(0.02)
    raise AssertionError("condition not met within 5 s")


def test_first_block_has_no_gap_and_later_gaps_come_from_timestamps():
    state = ticker.TickerState()
    first = state.update(block(100, ts=1_000_000), now=10.0)
    assert (first.height, first.txs) == (100, 0)
    assert first.hash_prefix == f"{100:064x}"[: ticker.HASH_CHARS]
    assert first.gap is None
    second = state.update(block(101, ts=1_012_500), now=99.0)
    assert second.gap == 12.5  # timestamps win over arrival time: a reconnect replay burst still shows real gaps


def test_gap_falls_back_to_arrival_time_and_never_goes_negative():
    state = ticker.TickerState()
    state.update(block(1), now=10.0)
    assert state.update(block(2), now=17.25).gap == 7.25  # no timestamps: arrival time
    mixed = ticker.TickerState()
    mixed.update(block(1, ts=5_000), now=1.0)
    assert mixed.update(block(2), now=4.0).gap == 3.0  # only the previous block has a timestamp
    skewed = ticker.TickerState()
    skewed.update(block(1, ts=9_000), now=1.0)
    assert skewed.update(block(2, ts=8_000), now=2.0).gap == 0.0  # clock skew never shows a negative gap


def test_line_and_terminal_renderer(capsys):
    view = ticker.BlockView(101, "abcdef123456", 3, 12.5)
    assert view.line() == "block 101  abcdef123456...  txs 3  +12.5 s"
    assert ticker.BlockView(100, "abcdef123456", 0, None).line().endswith("(first block)")
    renderer = ticker.TerminalRenderer()
    renderer.show(view)
    renderer.status("connecting")
    renderer.close()
    out = capsys.readouterr().out
    assert "block 101  abcdef123456...  txs 3  +12.5 s\n" in out and "connecting\n" in out


def test_make_renderer_terminal_and_unknown():
    assert isinstance(ticker.make_renderer("terminal"), ticker.TerminalRenderer)
    with pytest.raises(SystemExit, match="unknown display"):
        ticker.make_renderer("hdmi")


def test_ssd1306_without_the_display_library_exits_with_an_install_hint(monkeypatch):
    if importlib.util.find_spec("luma") is not None:
        pytest.skip("luma is installed; the missing-library path cannot be exercised")
    monkeypatch.syspath_prepend(str(TICKER_DIR))
    with pytest.raises(SystemExit, match="requirements.txt"):
        ticker.make_renderer("ssd1306")


async def test_initial_connect_is_retried_and_never_exits(monkeypatch):
    monkeypatch.setattr(ticker, "CONNECT_RETRY_DELAY", 0.02)
    probe = socket.socket()
    probe.bind(("127.0.0.1", 0))
    port = probe.getsockname()[1]
    probe.close()  # nothing listens on this port: every connect is refused
    renderer = RecordingRenderer()
    task = asyncio.create_task(ticker.run(f"ws://127.0.0.1:{port}", renderer))
    try:
        await wait_until(lambda: sum("retrying" in s for s in renderer.statuses) >= 2)
        assert not task.done()
    finally:
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task


async def test_blocks_keep_rendering_across_a_dropped_socket(monkeypatch):
    connections = 0
    subscribes = []

    async def node(ws):
        nonlocal connections
        connections += 1
        height = 6 + connections  # 7 on the first socket, 8 on the second
        async for raw in ws:
            q = json.loads(raw)
            if q["method"] == "janzeer_subscribe":
                subscribes.append(q["params"])
                await ws.send(json.dumps({"jsonrpc": "2.0", "id": q["id"], "result": "00112233aabbccdd"}))
                note = {"jsonrpc": "2.0", "method": "janzeer_subscription",
                        "params": {"subscription": "00112233aabbccdd", "result": block(height, ts=height * 10_000)}}
                await ws.send(json.dumps(note))
                if connections == 1:
                    await ws.close()  # drop the first socket right after the first block
            else:
                await ws.send(json.dumps({"jsonrpc": "2.0", "id": q["id"], "result": True}))

    server = await websockets.serve(node, "127.0.0.1", 0)
    url = f"ws://127.0.0.1:{server.sockets[0].getsockname()[1]}"

    class FastWs(ticker.JanzeerRpcWs):
        def __init__(self, url, **options):
            super().__init__(url, reconnect_delay=0.02, **options)

    monkeypatch.setattr(ticker, "JanzeerRpcWs", FastWs)
    renderer = RecordingRenderer()
    task = asyncio.create_task(ticker.run(url, renderer))
    try:
        await wait_until(lambda: len(renderer.views) >= 2 and "reconnected" in renderer.statuses)
        assert not task.done()
        assert [v.height for v in renderer.views] == [7, 8]
        assert renderer.views[1].gap == 10.0
        assert "connection lost, reconnecting..." in renderer.statuses
        assert subscribes[0]["kind"] == "newBlocks" and "fromHeight" not in subscribes[0]["params"]
        assert subscribes[1]["params"]["fromHeight"] == 8  # resumed right after the last block shown
    finally:
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task
        server.close()
        await server.wait_closed()
