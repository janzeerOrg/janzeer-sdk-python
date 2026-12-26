# Changelog

All notable changes to this package. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)
and the package follows [Semantic Versioning](https://semver.org/).

## Unreleased

- **Fixed: a second dropped socket could start a second reconnect loop.** Both loops then re-issued every subscription on the next connect, duplicating them server-side and leaking the node's 16-subscriptions-per-socket slots. One reconnect loop runs at a time now, and `close()` cancels a pending retry instead of leaving it asleep for up to 30 s.
- **Pi ticker example.** `examples/pi_ticker/` shows each new block (height, hash prefix, transaction count, seconds since the previous block) on the terminal or an SSD1306 I2C OLED, retries the initial connect, and comes with a `systemd` unit in its README (#13).

## 0.1.14 — 2026-12-23

Verified against node **0.1.17** (API 1.1.0 / protocol 3.4.0). No library change.

- `SPEC_VERSION["node"]` is **0.1.17** (node 0.1.17: a smaller ledger for operators — reward receipts are built on demand instead of stored, and the old rows are removed in the background; the API answers are identical byte for byte, API 1.1.0 and the wire protocol are unchanged).

## 0.1.13 — 2026-12-22

Verified against node **0.1.16** (API 1.1.0 / protocol 3.4.0).

- **Fixed: `format_jnz` printed `-0 JNZ`.** A negative amount that is zero after the cut (`format_jnz("-0.001", decimals=2)`, or `"-0"`) now prints `0 JNZ`. Amounts that are not zero keep their sign.
- **Shared formatting vectors.** `amount-format-vectors.json` from the conformance repository is vendored and tested: 45 formatting cases, 12 inputs that must be rejected, 8 parsing cases. All five SDKs print the same strings.

## 0.1.12 — 2026-12-21

Verified against node **0.1.16** (API 1.1.0 / protocol 3.4.0).

- **Fixed: `format_jnz` with a negative `decimals`.** A negative value cut digits from the end of the input, so `format_jnz("1.2", decimals=-1)` printed `1 JNZ` while `"1.20"` printed `1.2 JNZ`. It now raises `ValueError` (and `TypeError` for a value that is not an `int`); `decimals=0` still gives whole coins. Display only: no amount that is signed or sent was affected. Reported by an outside contributor (#21).
- **Telegram bot example.** `examples/telegram_bot/` is a read-only bot on the asyncio JSON-RPC client: `/block`, `/balance <address>`, `/tx <hash>`, with a `systemd` unit in its README. By an outside contributor (#20).
- Type check: clean with `mypy` 2.5 (the finality result's type is named). No runtime change.

## 0.1.11 — 2026-12-10

Verified against node **0.1.16** (API 1.1.0 / protocol 3.4.0). No behaviour change.

- Type check: `mypy` 1.11, the lowest version the `dev` extra allows, reported `union-attr` in `JanzeerRpcWs.call`; newer versions did not. Fixed with a local variable; no runtime change. Found by an outside contributor (pull request #15).
- Docs: the README describes the network as a permissionless Layer-1.

## 0.1.10 — 2026-12-06

Verified against node **0.1.16** (API 1.1.0 / protocol 3.4.0). No library change.

- `SPEC_VERSION["node"]` is **0.1.16** (node 0.1.16: reliability release for operators — the embedded database repairs itself and keeps a daily snapshot, a validator that falls behind catches up; API 1.1.0 and the wire protocol are unchanged, so nothing changes for applications).

## 0.1.9 — 2026-11-25

Verified against node **0.1.15** (API 1.1.0 / protocol 3.4.0). No library change.

- **Accept payment example.** `examples/08_accept_payment.py` shows accepting a payment by watching an address for a matching transfer (memo + amount), confirming finality, and exiting; README lists the example (#5).
- `SPEC_VERSION["node"]` is **0.1.15** (node 0.1.15: consensus safety release, vote lock active from block #357,023; API 1.1.0 unchanged, wire protocol 3.4.0 until that block and 3.5.0 from it. The SDK speaks HTTP only, so nothing changes for applications).

## 0.1.8 — 2026-11-17

No code change; node pin unchanged (**0.1.14**, API 1.1.0, protocol 3.4.0).

- **Arabic translation of the "Wallet and keys" guide**: [`docs/ar/wallet-and-keys.md`](docs/ar/wallet-and-keys.md) with right-to-left layout and localized technical terminology. Contributed by @genda-benjamin (#6, #9).

## 0.1.7 — 2026-11-13

No API change. `SPEC_VERSION["node"]` is **0.1.14** (node 0.1.14: supply endpoints `/api/v1/supply`, `/supply/total`, `/supply/circulating`, and circulating supply counted the standard way; API 1.1.0 / protocol 3.4.0 unchanged, rolling upgrade).

## 0.1.6 — 2026-11-12

No API change; node pin unchanged (**0.1.13**, API 1.1.0, protocol 3.4.0).

- **Asyncio guide and example.** `examples/07_async_quickstart_transfer.py` and [docs/asyncio.md](docs/asyncio.md) show the
  end-to-end asyncio path (`AsyncJanzeerClient` → sign → submit → `await_finality`), the blocking/async name pairs and how to
  share one `httpx.AsyncClient`. Contributed by @HarshRajSinghania (#3, #4).

## 0.1.5 — 2026-11-11

No API change. `SPEC_VERSION["node"]` is **0.1.13** (node hardening release after a full review: a peer is counted only under the key it proved in the handshake, a next-slot vote no longer discards the current slot, one reward transaction per block, format checks at intake, rate limit on `/rpc/ws`; API 1.1.0 / protocol 3.4.0 unchanged, rolling upgrade).

## 0.1.4 — 2026-11-11

Reliability fixes from a code review. Node pin unchanged (**0.1.12**, API 1.1.0 / protocol 3.4.0). No API change.

- **Amounts accept ASCII digits only.** The coin-amount pattern used `\d`, which in a `str` pattern also matches Arabic-Indic and other Unicode digits: `"١٠"` was normalised, signed as 10 JNZ and sent verbatim. The other SDKs and the token path already refused it.
- **`wait_for_finality` / `await_finality` / `send_and_wait` over REST survives a dropped poll.** One transport error while polling (the transaction was already accepted) used to surface as a network error — which a caller can mistake for a failed send and resend. The REST branch now retries until the deadline, like the JSON-RPC branch.
- **WebSocket, resume after a reconnect.** A `newBlocks` stream now resumes right after the last block it delivered. It used to re-send the original `fromHeight`, so the node replayed every block again (thousands of duplicates on a long-lived stream), and a stream without `fromHeight` silently skipped the blocks committed during the outage. Blocks are delivered exactly once by height.
- **WebSocket, a failed resubscribe is retried.** A subscription whose re-creation failed (the socket dropped again, a call timed out) was removed for good with an `error` event as the only trace. It now stays registered and is re-created on the next attempt.

## 0.1.3 — 2026-11-09

No API change. `SPEC_VERSION["node"]` is **0.1.12** (node critical fix F-058: GraalVM native nodes could not sync across a block carrying a token transaction, fixed in 0.1.12 with a build-time guard; API 1.1.0 / protocol 3.4.0 unchanged).

## 0.1.2 — 2026-11-04

No API change; node pin unchanged (**0.1.11**, API 1.1.0, protocol 3.4.0).

- Examples: `examples/06_watch_new_blocks.py` streams newly finalized blocks over the WebSocket (`newBlocks`
  subscription) — contributed by [@SakarPaisen](https://github.com/SakarPaisen) (#2, closes #1). The timeout path catches
  `asyncio.TimeoutError`, which is what `asyncio.wait_for` raises on Python 3.10.

## 0.1.1 — 2026-11-01

No API change. `SPEC_VERSION["node"]` is **0.1.11** (node maintenance release: the `jz` command-line client ships in the
node bundle; `GET /info/version` now returns `version`, `apiVersion` and `protocolVersion` like `/info`; API 1.1.0 / protocol
3.4.0 unchanged).

## 0.1.0 — 2026-10-28

First release on PyPI, for node 0.1.10 (API 1.1.0, protocol 3.4.0); the source has been public since 2026-10-01 and was
verified against every node release from 0.1.0 to 0.1.10.

- Keys: BIP39 mnemonics, Janzeer seed and `m/0/0/0` derivation, addresses with the EIP-55 display form, RFC-6979
  low-S signatures.
- Transactions: transfer, validator registration and exit, JZT-1 token operations; unsigned / signed objects.
- Clients: REST and JSON-RPC over HTTP, blocking and `asyncio`; JSON-RPC over WebSocket with `newBlocks` and
  `addressActivity` subscriptions and automatic resubscription.
- Flows: `next_nonce`, `wait_for_finality`, `send_and_wait` and their async twins.
- Vault: PBKDF2-HMAC-SHA256 (250,000 rounds) + AES-256-GCM, interoperable with the TypeScript, Dart and Kotlin SDKs.
- WebSocket: a subscription is registered when its answer is read, so a notification sent right behind the answer is
  never dropped.
- Conformance: all vectors (format v2) and the 14-step end-to-end flow.
