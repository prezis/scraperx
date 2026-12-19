# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [1.14.0] — 2026-12-19

The distribution name is `prezis-scraperx`. The Python module and command remain `scraperx`.

### Fixed

- The GitHub CLI validates repository links before opening the optional cache. Tests use temporary database paths, including on a read-only home directory.
- Failed core metadata requests now return `not_found` or `unavailable` with `trust: null`, a reason and a nonzero exit. They skip verdict logging. A missing optional README still allows a score.
- Keep the repository analyzer's authorization header on the initial request only.

- Resolve cataloged index symbols, continuous futures and broker CFDs before generic exchange guesses. Return an explicit status for ambiguous and unsupported identifiers.
- Restored locked installs with the optional `tv-resolve` extra. The distribution `tradingview-datafeed` supplies the `tvDatafeed` module.
- Preserved explicit exchange prefixes and separated provider failures from negative lookup results. Inconclusive results return `unavailable` (exit 2) and bypass the cache.

### Added

- GitHub reports identify their scope and retain deep-link targets. Use `github --file` for verified, numbered text at a pinned commit and `github --org` for paginated public repositories with explicit completeness.

- Verify unknown tickers against public FTMO, Topstep, The5ers and XTB directories on demand. Cache verified listings locally for 24 hours with source and timestamp, offline mode and forced refresh.
- Cross-check xStocks with Kraken and issuer metadata. Disambiguate SPYx from the SPYX ETF and distinguish crypto indices, market capitalization and dominance.
- Built-in `market-map` lookup, provider and instrument filters, source links and comparisons across index families. Delayed feed identifiers remain visible.
- `spot-bar` reads one Binance Spot candle by UTC open, with an optional local comparison of all five OHLCV fields. Open candles are marked provisional.
- YouTube `--language` and automatic original caption selection, with Whisper detection for ambiguous tracks (#23).
- Wayback CDX `collapse`, `from_ts` and `to_ts` with calendar-aware inclusive bounds (#15, #16).
- Regression tests for single and multiple quota limits and the empty case (#14).

- `scraperx pumpfun` looks up public Pump.fun profiles in both directions, reports conflicts and exports caller rankings as JSON or CSV.
- `scraperx pump-posts` validates recent callout timestamps. `scraperx pump-board` parses saved or rendered public ranking tables.
- The packaged skill covers profile matching, buyer PnL horizons and callout attribution limits.

### Changed

- Updated minimum versions for setuptools, pytest-cov, twscrape, Beautiful Soup and Playwright.

- Updated Scrapling capability checks for 0.5.4 while retaining support for earlier releases.

## [1.13.0] — 2026-10-28

### Added — X, Reddit and Telegram without logging in; the scraperx skill ships with the package

* **Claude Code skill as part of the product**: `scraperx/skills/scraperx/SKILL.md` ships inside the package;
  `scraperx skill install|status|path`; the repository is also a Claude Code plugin marketplace
  (`claude plugin marketplace add prezis/scraperx`, `claude plugin install scraperx@scraperx`); the CLI proposes the
  install once a day when Claude Code is present without a current skill; `scraperx doctor` reports it.
* **X without an X account or key**: search (`#tag`, `"phrase"`, `from:`, `since:`) through public Nitter instances'
  search RSS (`scraperx.nitter`, instance rotation, `SCRAPERX_NITTER_INSTANCES`), in the `search_tweets` auto order
  after the keyed backends; account timelines, replies and trends through the FxTwitter v2 API
  (`scraperx.x_timeline`, retries, Nitter fallback); `Tweet.reposted_by`. CLI `scraperx x user|replies|trends`.
* **Keyed X search backends**: Desearch (Bittensor subnet 22, `SCRAPERX_DESEARCH_API_KEY`) and Brave Search API
  (`SCRAPERX_BRAVE_API_KEY`); DuckDuckGo's bot-check page is now reported by name.
* **Reddit**: the redlib parser reads post and comment blocks (exact scores, authors, times, flair, bodies, comment
  trees; sidebar links are no longer posts); site-wide search; mirror rotation and paging past 25 posts;
  `scraperx.reddit_archive` (Arctic Shift) for comment search and author history; `score_as_of` on every post and
  comment. CLI `scraperx reddit search|sub|thread|comments|user`.
* **Telegram public channels** through the `t.me/s/` web preview (`scraperx.telegram`, CLI `scraperx telegram`).
* **Bluesky without an account** (`scraperx.bluesky`, CLI `scraperx bluesky search|user|thread|profile`); search is the
  first result page only (Bluesky refuses the next one without login).
* **Mirrors and Nitter instances are ranked by their recorded success** across processes (method-telemetry namespaces
  `reddit_mirror_plain|stealth`, `nitter_search|user`).
* **Skill eval suite** (`evals/`, `claude plugin eval`): 6 cases; every routing case 1.00 with the plugin, 0.00 without.

### Fixed

* `smart_fetch` counted any non-empty body as success: HTTP ≥ 400 pages and vendor block pages served with 200
  (`detect_block_page`: Cloudflare, Imperva, DataDome, PerimeterX, Akamai, Anubis, Gandalf, Jina) are failures now;
  the keyless Jina leg (0 successes in 2,363 attempts) runs only with `JINA_API_KEY`.
* The CLI strips terminal control characters from everything it prints (scraped text is untrusted).
* Desearch / Brave calls name their User-Agent: Cloudflare refused Python's default one (error 1010) and it read as a
  key problem (#22); refusals are now classified from the response body.
* Reddit mirror tiers: a 200 counts only when it is a redlib page (`#column_one`); the fixed 2 s post-load wait is gone
  (measured: no content lost); old.reddit's login redirect is named.
* Explorer chips parse single-quoted markup (issue #21).
* The offline test suite passes without DNS (stand-in addresses for the test hosts).

## [1.12.0] — 2026-10-20

### Added — Scrapling, wired in properly (see `docs/SCRAPLING.md`)

Scrapling 0.5 (2026-10-17) made breaking changes, and an audit of what scraperx actually used of it found
that most of Scrapling was not reachable at all. This release closes that, and makes scraperx *remember* it.

* **`scraperx.site_crawl.crawl()`** (exported as `scraperx.crawl`): Scrapling's Spider framework behind guard
  rails: SSRF check on every start URL AND every followed link, same-domain by default, a hard page budget counted
  at schedule time, robots.txt + AutoThrottle on, runs from sync code and from inside a running event loop,
  optional stealth browser / proxy rotation / pause-resume checkpoints / any Scrapling spider template via `spider_cls=`.
* **`scraperx.page_markdown`** (`html_to_markdown`, `fetch_markdown`): sanitised, LLM-ready Markdown. Adds a scraperx
  pass for hiding tricks Scrapling 0.5 keeps (`hidden` attribute, `left:-9999px`, negative `text-indent`, clip, scale(0)).
* **`scraperx.adaptive_select.parse`** (`scraperx.adaptive_parse`): Scrapling's adaptive selectors (learn an element,
  relocate it after a redesign). Memory is one SQLite file per host.
* **`StealthSessionHandle.save_state/load_state`**: log in once, reuse the login across runs (0.5).
* **`scraperx.scrapling_caps`** + generated **`docs/SCRAPLING.md`**: every Scrapling feature with its status, entry point
  and note, plus `check_upstream()` that reports public symbols upstream added or removed. Tests turn drift into red.
* `tests/live/scrapling_live_probe.py`: a real Chromium against a local site, 25 checks (run it by hand after upgrades).
* New extras: `crawl`, `markdown`.

### Fixed — would have broken on the first `pip install -U scrapling`

* `fetch_stealth_xhr` and `StealthSessionHandle.fetch_xhr` used `capture_xhr`, which Scrapling 0.5 deleted (it now raises
  `TypeError`). They now use `record_requests=True` + `session.network` on 0.5 and keep `capture_xhr` on 0.4.x, switched by
  feature detection, with the same return contract. XHR/fetch only (images are not returned), and a session returns only
  the LAST fetch's traffic. Verified live in a real Chromium.
* The pin `scrapling[fetchers]>=0.4.12` has no upper bound by design: both generations are supported and tested.
  (The repo `.venv` actually held 0.4.8, below the declared floor; it now runs 0.5.)

### Upstream quirks found and neutralised (measured, documented in the code)

* Spider `allowed_domains` is compared with `host:port`: on any non-default port every link was counted offsite and the
  crawl stopped after the start page. `crawl()` passes both forms.
* Adaptive-selector memory collapses all hosts without a public TLD (`localhost`, IPs, `.internal`) into one key.

### Docs

* README: version badge and the stale "Current: 1.3.0" line corrected; `smart_fetch`'s `adaptive=` (cascade ranking) is
  now explicitly distinguished from Scrapling's adaptive selectors, which it was never related to.

## [1.11.1] — 2026-09-15

### Fixed — both browser legs were unreachable from every async caller

`smart_fetch`'s `playwright` and `scrapling_stealth` legs drive Playwright's **sync**
API. Playwright refuses that API on a thread that owns a running asyncio loop and
raises immediately, so a caller shaped `async def f(): smart_fetch(url)` lost BOTH
bot-bypass legs — deterministically, in under 60 ms. Not a wall: a structural
impossibility that no retry, ranking, profile or stealth option could fix.

**Measured, not theorised.** Same URL, same leg:

| arm | result |
|---|---|
| sync context (control) | ok=True, playwright, 0.57 s |
| inside `asyncio.run` | FAIL in 0.00 s |
| inside `asyncio.run`, stealth | FAIL in 0.08 s |

And in production, from `~/.scraperx/method-telemetry.jsonl` — 9 205 attempts against
`dexscreener.com`: **playwright 0/2292, scrapling_stealth 0/2292**, jina 0/2318,
urllib 36/2332. Every browser attempt came from ca-gate's
`upstream/dexscreener.py::_scraperx_fallback`, an `async def` calling `smart_fetch`
directly. The 14–54 ms failure latencies in that ledger are the fingerprint: far too
fast to be a network wall. The 1.11.0 adaptive cascade was faithfully ranking four
legs that could not win — the ledger was right and useless at the same time.

`_call_leg()` now runs the two Playwright-backed legs in a worker thread when the
calling thread owns a loop. A worker thread owns no loop, so the sync API is legal
there.

- **No loop → called inline, exactly as before.** A sync caller pays nothing for a
  thread it does not need.
- **Only the Playwright-backed legs are offloaded.** `jina` and `urllib` are stdlib
  HTTP and loop-safe; moving them too would silently change the threading model for
  every caller.
- **Exceptions propagate unchanged.** A WALL must stay distinguishable from a broken
  call shape, or the ledger learns the wrong lesson.
- **The consumer needs no change.** The wire is inside the library, so every existing
  async caller is fixed by upgrading.

Live verification after the fix (same arm that failed, real browsers): playwright
`ok=True 200` in 0.41 s, scrapling_stealth `ok=True 200` in 3.27 s, and
`dexscreener.com` `ok=True 200`, 1.94 MB, no challenge page.

8 new contract tests lock **where** a leg executes, not what it returns.

### Note — the documented DexScreener parse recipe is stale (not a code change)

With the fetch working again, the regex published for extracting token CAs returns
**0** on a 200 that carries 812 addresses. DexScreener's embedded payload gained a
`$typeName` field and now orders `address` before `symbol`, so a pattern anchored on
field ORDER cannot match. Anchor on the object and read fields BY KEY instead —
measured on the same bytes: old 0, new 100 rows / 80 unique tokens.

## [1.11.0] — 2026-08-02

### Changed — the cascade LEARNS which leg works, per host

`smart_fetch` walked a frozen constant: jina → urllib → playwright → stealth. On a
walled host that is 403, 403, 403, 200 — in that exact order, every time, forever.
**Three wasted attempts per URL for the life of the project**, while a self-learning
ledger (`method_telemetry`, shipped 1.8.0) sat in the tree wired into `reddit.py`
and nothing else.

Now every attempt is recorded and the order is ranked from that history:

```python
smart_fetch(url)                      # ledger picks the order
smart_fetch(url, prefer="jina")       # jina first; ledger orders the FALLBACKS
smart_fetch(url, adaptive=False)      # frozen order, as before
```

- **Ranking is PER HOST.** jina may be perfect for one site and useless for the next;
  a global average would hide both facts and be wrong for both.
- **An explicit `prefer` is an instruction, not a suggestion.** Telemetry reorders
  what comes *behind* it and never demotes the leg the caller named. `prefer` now
  defaults to `None` ("no preference — you decide"), which is what lets the two
  cases be told apart at all.
- **An empty ledger changes nothing.** Below `MIN_SAMPLES` (5) events the scorer
  returns a neutral prior and the default order stands, so behaviour is identical
  until there is real evidence. One lucky win is noise.
- **An empty body counts as a failure.** A leg that answers with nothing is exactly
  the outcome that should be demoted next time.
- **Fail-open LOCALLY.** `method_telemetry` is already fail-open internally, but
  relying on another module's internals for a safety guarantee is how a guarantee
  silently disappears — proven twice today. Both the ranking read and the recording
  write are wrapped here; a broken ledger cannot break a fetch.

### Tests

10 new tests in `tests/test_fetch_adaptive.py`, and they exist because **the full
suite passed without them**: with an empty ledger nothing new is exercised, so every
pre-existing test proved only the old behaviour. Each new test seeds the ledger
first, so the promotion is actually observed — including per-host scoping,
explicit-prefer precedence, the MIN_SAMPLES floor, and a fetch that still succeeds
when both telemetry calls raise.

Ledger isolation was inherited free: `tests/conftest.py` already redirected
`SCRAPERX_METHOD_TELEMETRY_PATH` to `tmp_path` when reddit.py got telemetry.
Verified after the run — the real ledger is untouched (51 lines, all `reddit`).

923 passing, random order.

## [1.10.0] — 2026-08-02

### Added — N URLs on ONE browser

1.9.0 made the *cookie* survive across calls. It did nothing about *browser start*:
every stealth fetch still built and tore down a whole Chromium. This closes that.

- **`stealth_session(...)`** — context manager, the primary surface. Hand it a profile,
  drive your own loop:

  ```python
  with stealth_session(profile="~/.cache/scraperx/profiles/example.com") as s:
      for url in urls:
          content, status = s.fetch(url)
  ```
  It is the primary surface (not the list form) because the two heaviest real
  consumers — `reddit.py`'s tier ladder and cex-gate's classify loop — interleave
  their own logic between fetches and cannot be inverted into "hand me a URL list".

- **`fetch_stealth_session(urls, ...)`** — convenience generator over the above,
  yielding a `StealthPageResult` per URL. For when you genuinely just have a list.
- **`StealthPageResult`** — `url / index / content / http_status / error / error_kind /
  elapsed_ms`, with `.ok` mirroring the cascade's empty-body-only test. It does NOT
  interpret `http_status`, exactly as `smart_fetch` does not.
- **`StealthSessionHandle`** — `.fetch()`, `.fetch_xhr()`, `.stats` (fetches / failures /
  restarts). Log the stats: nobody has yet measured a long-lived session.

**This is ADOPT, not BUILD.** `StealthyFetcher.fetch(url, **kwargs)` is literally
`with StealthySession(**kwargs) as engine: return engine.fetch(url)` — verified by
reading the installed 0.4.12. Hoisting that `with` out of per-call scope *is* the
whole feature.

**The rule that shapes the implementation, and it is not stylistic:** everything is
passed at CONSTRUCTION and `session.fetch(url)` is called with NO kwargs. Upstream's
per-fetch validator iterates only its own known field names, so any other key is never
read and never raises — `session.fetch(url, **flat_dict)` would SILENTLY DROP
`user_data_dir`, `headless` and `capture_xhr`, and the batch would run cookie-less
while every result looked healthy. That is the 1.9.0 regression re-introduced one layer
up. `test_fetch_receives_url_only_and_no_kwargs` pins it, and was verified to fail
against a deliberately naive implementation.

### Failure semantics (the reason a batch API needs its own design)

- A site/transport failure on URL 7 of 20 does **not** abort. It is yielded with a
  type-prefixed message and `error_kind="fetch"`; URL 8 continues on the same warm
  session, because a raising fetch does not poison it — the page is reclaimed and the
  context (with its clearance) survives.
- A **code defect** (`TypeError`/`ValueError`/…) **re-raises and aborts.** Three
  independent signals keep it distinguishable from a wall: it aborts (a wall never
  does), it is a traceback rather than a string in a field, and `error_kind` is a
  machine-readable enum. This is the class-5 POISONED-EVIDENCE rule applied at design
  time — the failure it kills is arity drift reported as 20 identical "blocks".
- `max_total_seconds` is a **between-URL** gate; the remainder is yielded as
  `error_kind="skipped"`, never silently dropped. It cannot interrupt a wedged
  in-flight fetch (sync Playwright blocks and is not interruptible).
- **Pool-wedge self-heal:** a `RuntimeError: Maximum page limit` closes and restarts the
  same session object and retries that URL once, bounded at 2 restarts per batch.

### Changed

- **`_build_stealth_kwargs()` is now the single place the Scrapling kwarg dict is
  built.** `fetch_stealth`, `fetch_stealth_xhr` and `stealth_session` all route through
  it, so the timeout floor and curated defaults cannot drift. The dict had been written
  out twice; that is how a divergence hides for months. Body decoding likewise
  collapsed into `_decode_body()`. Behaviour-preserving — the existing 24 tests, which
  assert the exact kwargs both functions pass, stayed green through the refactor.
- The session path injects `selector_config` with `huge_tree=True`. Verified asymmetry:
  `StealthyFetcher.fetch` injects it before constructing its session, a hand-built
  `StealthySession` gets `{}`. Our proven DexScreener case is a 1.4 MB page — exactly
  where lxml's huge_tree matters.
- `retries` defaults to **1**, not upstream's 3: three retries burn three full
  navigation timeouts plus two sleeps on every dead URL, turning the amortization win
  into a loss on any list with dead links.

### Rejected on purpose

- **`max_pages` > 1 now raises `ValueError`.** Verified lying knob:
  `StealthySession(max_pages=5).max_pages` is `1` while `_config` says `5`, because
  `__init__` calls a bare `super().__init__()`. Fetches are serial regardless —
  `fetch()` blocks. Rejected loudly rather than accepted and ignored.
  `test_upstream_sync_max_pages_still_ignored` is a canary that goes red the day
  upstream fixes it.
- No async surface, no per-URL `xhr_pattern` (session-scoped upstream), no per-URL
  `proxy` (crashes on persistent sessions), no cache integration, no cascade
  integration. Each is a verified impossibility or crash, not a preference.

### ⚠ Upgrading scrapling REQUIRES re-installing the browser

Bumping 0.4.7 → 0.4.12 raised the pinned Chromium to **1228**; this box had 1208/1217, so
**every stealth call died** — including the already-shipped `fetch_stealth`, not just the
new session surface:

```
Error: BrowserType.launch_persistent_context: Executable doesn't exist at
  ~/.cache/ms-playwright/chromium-1228/chrome-linux64/chrome
```

Fix: `python3 -m patchright install chromium` (no root; ~114 MB into `~/.cache`).

**This is the lesson, not the footnote:** 891 offline tests were green while the feature
was completely dead. A mocked suite cannot see a missing binary. One live run caught it
in seconds. After any `scrapling` upgrade, run the browser install AND one live fetch.

### Measured (2026-08-02, live, `example.com` ×3 per arm)

The wall-clock claim is no longer a guess:

| | one-shot ×3 | ONE session ×3 |
|---|---|---|
| total | **2.6 s** | **1.3 s** |
| browser start | paid 3× | 0.3 s, once |
| per fetch | 957 / 799 / 818 ms | 408 / 246 / **233 ms** |

**Session wins ~50%**, and the marginal fetch is ~3.5× cheaper. Deliberately measured on
an UNWALLED site so the number isolates browser-start amortization — which is exactly the
half that remained after 1.9.0 recovered clearance persistence. The win grows with N.

### Still not verified

Whether Cloudflare re-challenges by session age inside a long-lived session; whether two
sessions on one profile dir collide on the Chromium lock; and the pool-wedge trigger
itself (control flow read, trigger never forced). 21 new offline tests, 891 passing.

## [1.9.0] — 2026-08-02

### Added

- **`smart_fetch(..., stealth_profile=...)` — persistent, cookie-carrying stealth sessions.**
  The stealth leg can finally be handed a browser profile directory, so Cloudflare
  clearance and any established login **survive across calls and across process
  restarts**, instead of every fetch starting cold and re-paying the 30-90 s
  Turnstile round-trip.

  This was never a missing capability — it was a missing wire. Scrapling has
  always taken `StealthySession(user_data_dir=...)` (the persistent
  `launch_persistent_context` branch) and our own `fetch_stealth()` has always
  forwarded arbitrary kwargs. But `_fetch_scrapling_stealth` called
  `fetch_stealth(url, timeout=timeout)` — timeout was the only knob — and
  `smart_fetch` had no parameter to express a profile. **Zero call sites in the
  entire tree ever passed one.** The feature was installed, documented upstream,
  and unreachable.

  ```python
  smart_fetch(url, prefer="scrapling_stealth",
              stealth_profile="~/.cache/scraperx/profiles/example.com")
  ```

- **`smart_fetch(..., stealth_kwargs={...})`** — escape hatch forwarded verbatim to
  the stealth leg (`proxy`, `useragent`, `locale`, `timezone_id`, `block_ads`,
  `real_chrome`, `retries`, …). Authoritative key list:
  `scrapling.engines._browsers._types`. Merged after `stealth_profile`, so an
  explicit `user_data_dir` wins. ⚠ `proxy_rotator` disables persistence upstream —
  the two are mutually exclusive branches, not composable options.

- **`tests/test_stealth_session_wiring.py`** — 8 offline tests pinning the wire
  itself (shorthand → `user_data_dir`, directory creation, `~` expansion, verbatim
  kwarg forwarding, documented precedence, merge-not-replace, and two calls sharing
  one profile). Verified to bite: 7 of the 8 fail against the pre-fix `fetch.py`.

### Changed

- **`scrapling` upgraded 0.4.7 → 0.4.12** (was 5 releases / 3.5 months behind; nothing
  pinned us — `pyproject.toml` says `>=0.4.7`). Stale browser fingerprints are
  themselves a detection signal, and 0.4.9 is reported to fix browser navigation when
  `init_script` is combined with `user_data_dir` — precisely the persistent path this
  release wires up. *(That specific release note was read from the upstream changelog
  by a subagent and not independently re-verified here; the upgrade stands on the
  version gap alone.)* Full suite green on 0.4.12: 858 passed.

- `_fetch_scrapling_stealth()` gained a keyword-only `extra_kwargs`. Options are bound
  with `functools.partial` so the cascade dispatch loop still calls every leg with the
  same `(url, timeout)` signature — existing monkeypatch-by-name tests are untouched.

## [1.8.0] — 2026-08-02

> **Consolidating release — reconciles 4 months of unversioned work.**
>
> Version discipline lapsed after `1.7.0` (2026-04-26): **14 commits, 7 of them
> feature drops, all shipped under the same version string.** That is not a
> cosmetic problem — it is what made the 2026-08-02 outage possible. The
> pip-installed copy of `scraperx` was a strict SUBSET of this source (missing
> `scrapling_stealth`, `reddit`, `silent_video_ocr`, `docs_crawler`,
> `fingerprint_audit`, `method_telemetry`) **while reporting the same version
> 1.7.0**, so nothing — not pip, not a human, not an agent — could detect the
> drift. Six documented capabilities were silently unavailable for weeks, and
> the project wiki advertised them the whole time.
>
> Three bookkeeping surfaces had three different truths: `pyproject.toml` said
> 1.7.0, this CHANGELOG's last release said 1.4.3, and the code shipped six
> modules beyond both. `tests/test_version_consistency.py` now makes that
> divergence a **test failure** instead of a silent liability.

### Added — since 1.7.0 (each with the commit that shipped it)

- **`scrapling_stealth`** (`5f08f64`, 2026-05-16) — Cloudflare/Turnstile bypass leg via
  Scrapling's `StealthyFetcher`. `fetch_stealth()` and `fetch_stealth_xhr()`.
  Proven 2026-05-06 on `intel.arkm.com`, 2026-05-31 on DexScreener Base trending
  (403 → 200, 94 token CAs).
- **`reddit`** (`83b65ea`, 2026-07-19) — `RedditScraper`, no-login tiered access
  (old.reddit.com + `.json` endpoints, `fetch_stealth` for walled pages).
  Earlier `8e767f9` (2026-04-27) added jittered inter-sub cooldown and
  retry-with-backoff on 403/429.
- **`method_telemetry`** (`83b65ea`, 2026-07-19) — self-learning cascade ledger;
  `preferred_order()` / `record()`. Currently wired into `reddit.py` only.
- **`fingerprint_audit`** (`5892b0e`, 2026-07-16) — self-verifies the stealth
  fingerprint, the layer Scrapling itself lacks. `diagnose_403()` separates
  `fingerprint` / `ip` / `behavior-or-account` / `not-403`.
- **`silent_video_ocr`** (`5b138b5` + `94cbb35`, 2026-05-17) — frame-OCR for silent
  screen-recordings; auto-fallback from the tweet-video path.
- **`docs_crawler`** (`bef68a0`, 2026-05-03) — exhaustive documentation-site crawler.
- **6 OSINT scraping primitives** ported from wojak-wojtek (`938489a`, 2026-05-01).
- **`explorer_label`** (`0bb896c`, 2026-05-01) — chip extraction from Etherscan-family pages.
- **`fetch_stealth_xhr` contract lock** (`8a3f1d6`, 2026-08-02) — 3 tests pinning the
  required `xhr_pattern` argument and the 3-tuple return. A consumer had drifted to
  `fetch_stealth_xhr(url, timeout=90)` unpacked into two names; the resulting
  `TypeError` was swallowed by a broad handler that logged a line indistinguishable
  from a real Cloudflare block, so the call had **never executed once** while
  producing evidence that it had been walled.

### Fixed

- **Install drift is now detectable.** `tests/test_version_consistency.py` asserts
  `pyproject.toml` version == `scraperx.__version__` == newest CHANGELOG release
  heading. Any future feature drop that forgets the bump fails CI instead of
  silently shipping a phantom version.

### Note on earlier detail

Entries below this line that predate 1.5.0 were written contemporaneously. The
1.5.0/1.6.0/1.7.0 headings were reconstructed from git history on 2026-08-02 —
they were bumped in `pyproject.toml` at the time but never recorded here.

## [1.7.0] — 2026-04-26

### Added

- **TradingView symbol/exchange resolver with negative cache** (`c42a61b`, Phase 2.2 P1).

## [1.6.0] — 2026-04-26

### Added

- **Topic-first GitHub repo discovery** (`73ce24b`, Phase 2.2 P3).

## [1.5.0] — 2026-04-26

### Added

- **`smart_fetch` thin-client** (`64af337`) — Jina → urllib → Playwright cascade.
- `.gitleaksignore` for Solana mint-address false positives (`9e732ae`).

## Appendix — expanded detail for 1.8.0 items

> Not a release. This is the contemporaneous prose that sat in the old
> `[Unreleased]` section until 2026-08-02; it documents the DexScreener stealth
> proof and `docs_crawler` in more depth than the 1.8.0 summary above. Kept
> verbatim rather than deleted — the recipes are load-bearing.

### Added

- **`scrapling_stealth` proven on DexScreener (2026-05-31)** — `fetch_stealth(solve_cloudflare=True)` cracks DexScreener's Cloudflare-walled trending screener (`/base?rankBy=trendingScoreH6` → `403` via Jina/curl → `200` via StealthyFetcher, 94 Base trending token CAs). Recipe in the module docstring: parse the rendered HTML with regex `"baseToken":{"symbol":"..","address":"0x.."}` (the embedded JSON has `"totalSupply":undefined`, so `json.loads` fails). Install: `pip install 'scrapling[fetchers]' && scrapling install`. The `api.dexscreener.com/latest/dex/*` JSON endpoints stay keyless/un-walled; GeckoTerminal `networks/base/trending_pools` is a clean structured cross-check.
- **`scraperx/docs_crawler.py`** — exhaustive documentation-site crawler. Born from the IC API docs incident (2026-05-03) where an LLM agent claimed "I read the docs" while having only read 5 of 82 pages. The module:
  - Discovers URLs via `sitemap.xml` (with namespace-agnostic fallback for non-conformant XML) or explicit URL list.
  - Fetches each page via curl with a Mozilla UA — Cloudflare-resistant.
  - Extracts prose with a *less aggressive* HTML parser that recovers Docusaurus / VitePress / mkdocs-material content (prior mistake: skipping `<nav>`/`<header>`/`<footer>` along with `<script>` nuked breadcrumbs, sidebars, and 95% of the prose on Docusaurus sites).
  - Flags pages with `<500` chars as "shell candidates" needing playwright render — written to `_SHELLS.md`.
  - Writes `_DIGEST.md` with per-page byte/word counts so the caller can verify coverage at a glance.
  - URL validation defends against curl flag injection (URLs starting with `-`, line breaks, non-http schemes).
  - Path-traversal defence: resolved write paths must stay inside the output directory.
- **`scraperx docs-crawl <root_url>`** — new CLI subcommand. Default output dir `./docs-crawl-<host>/`. Flags: `--max-pages`, `--user-agent`, `--timeout`, `--sleep-between`, `--include-encoded-dups`.
- **22 tests** in `tests/test_docs_crawler.py` covering extractor robustness (nav/header/footer preservation, script/style stripping, runaway-newline guard), sitemap namespace fallback, URL validation (flag-injection guard, line-break rejection), slug safety, end-to-end crawl with stub curl.

### Use case

When an agent says "read every page of docs.example.com":
```bash
scraperx docs-crawl https://docs.example.com/
# → ./docs-crawl-docs.example.com/_DIGEST.md   ← byte-counted page index
# → ./docs-crawl-docs.example.com/*.txt        ← extracted prose, ready to grep
# → ./docs-crawl-docs.example.com/_SHELLS.md   ← pages that need playwright
```

Then any LLM/agent can `grep -l "<topic>" ./docs-crawl-*/` with confidence that nothing was silently skipped.

### Why this matters

Pre-`docs_crawler`, agents would either (a) read 3-5 prose pages and claim coverage, (b) crawl with a too-aggressive HTML parser that returned 83 bytes per page, or (c) download swagger YAML and conflate "have access to" with "have read." This module makes "I read every page" verifiable.

## [1.4.3] — 2026-04-25

Bug-fix release: production-grade SQLite WAL hygiene across all storage callsites. Important for anyone running scraperx components as long-lived daemons (BMW corpus ingester, Reddit/KBA/forum scrapers, GitHub analyzer in batch mode) — closes the unbounded-WAL disaster vector.

### Added

- **`scraperx/_sqlite_pragmas.py`** — shared `apply_pragmas(conn)` helper that applies the production-grade WAL hygiene stack (`journal_mode=WAL`, `journal_size_limit=64MB`, `synchronous=NORMAL`, `busy_timeout=5000`, `foreign_keys=ON`, `mmap_size=256MB`, `temp_store=MEMORY`). Idempotent. Per-connection PRAGMAs are LOST on close, so the helper MUST run on every new connection — that's why it's a function, not a one-time DB header write.
- **`tests/test_sqlite_pragmas.py`** — 7 tests covering the helper itself + end-to-end PRAGMA verification on `SocialDB`, `AvatarMatcher`, and `VerifiedAvatarRegistry`.

### Fixed

- **Closes the unbounded-WAL disaster vector** for long-running scraperx daemons (BMW corpus ingester, Reddit/KBA/forum scrapers running 24/7). Pre-1.4.3, `~/.scraperx/social.db` had `journal_size_limit=-1` (uncapped) — same root cause that produced an 87 GB WAL on a sister project. With `journal_size_limit=64MB` + `wal_autocheckpoint` defaults, the WAL is bounded by design.
- **`scraperx/social_db.py`** `SocialDB.__init__`: was setting only `PRAGMA journal_mode=WAL`. Now applies the full 7-PRAGMA stack via `apply_pragmas()`.
- **`scraperx/avatar_matcher.py`** `AvatarMatcher.__init__`: was setting only `PRAGMA journal_mode=WAL`. Now applies the full stack.
- **`scraperx/avatar_matcher.py`** `VerifiedAvatarRegistry.__init__`: was setting **NO PRAGMAs at all** — implicitly assumed another consumer (`SocialDB` / `AvatarMatcher`) had opened the shared `~/.scraperx/social.db` first. That assumption broke whenever a fresh process imported `VerifiedAvatarRegistry` standalone (e.g. the GitHub analyzer telemetry path). Now applies the full stack on every connect.

### Notes

The fix is fully additive — no schema migration, no behaviour change beyond performance + safety. Existing DB files keep working; the WAL bound only takes effect on the next checkpoint after upgrade.

Research grounding (2026): loke.dev "20GB WAL File That Shouldn't Exist", oneuptime "How to Set Up SQLite for Production Use", powersync "SQLite Optimizations For Ultra High-Performance", phiresky tune.md, sqlite.org/pragma.html.

## [1.4.2] — 2026-04-18

Telemetry: `--log-verdict` flag + agree/disagree corpus builder for calibrating v1.5.0.

### Added

- **`scraperx/github_analyzer/telemetry.py`** — `log_verdict(report, feedback=None)` appends one JSONL event to `~/.scraperx/verdicts.jsonl`. Fields: `timestamp`, `repo`, `url`, `overall`, `sub_scores` (all 4), `mentions_count`, `warnings_count`, `warnings[:5]`, `scraperx_version`, `feedback`. Returns `True/False` — never raises. Creates `~/.scraperx/` automatically.
- **`prompt_and_log_verdict(report)`** — interactive wrapper for CLI use. Logs the scoring event first (feedback-free), then prompts `Agree? [y/n/<reason>] (Enter to skip)` on stderr (safe for `--json` mode). User response coerced: `y/yes/agree/tak → "agree"`, `n/no/disagree/nie → "disagree"`, anything else stored as free-text.  Non-TTY stdin (pipes) is detected and silently skipped.
- **`scraperx github --log-verdict`** — new CLI flag. Fires `prompt_and_log_verdict` after output so it never delays the report rendering.
- **`_normalise_feedback(raw)`** — canonical alias coercion. Handles Polish (`tak`/`nie`) and common informal aliases (`ok`, `yep`, `nope`).
- **44 new tests** in `tests/test_github_telemetry.py` covering all feedback aliases, JSONL field correctness, multi-event append, warning cap, permission-error graceful return, non-TTY auto-skip, and timestamp ISO-8601-Z round-trip.

### Changed

- **`__version__` bumped to `1.4.2`** (1.4.1 was the metadata-enrichment commit; 1.4.2 adds telemetry).
- **`cli.py`** imports `prompt_and_log_verdict` from `telemetry`; `log_verdict` import removed (unused at CLI level — CLI always uses the interactive wrapper).

## [1.4.0] — 2026-04-18

Major feature release: deep GitHub repository trust analysis with scored verdicts, community mention aggregation across 6 dedicated platforms + 6 generic sites, GitHub Trending scraper, and graceful GPU-backed synthesis.

### Added — `scraperx.github_analyzer` module

- **`analyze_github_repo(url)` / `GithubAnalyzer`** — end-to-end pipeline: REST metadata → scoring → community mentions → optional web-search layer → LLM-synthesized 3-bullet verdict with inline citations + 0-100 overall score. Dependency-injected at every external call (GitHub token, SQLite cache, web-search fn, LLM fn) so the whole thing is unit-testable without a network.
- **`github_api.py`** — stdlib-only GitHub REST client. 8 endpoints: `get_repo`, `get_contributors`, `get_recent_commits`, `get_releases`, `get_top_forks`, `get_readme`, `get_workflows`, `get_advisories` (GHSA). Rate-limit header absorption + fail-fast pre-flight when the window is exhausted. Exceptions: `GithubAPIError`, `RepoNotFoundError`, `RateLimitExceededError(reset_at)`.
- **`scoring.py`** — 4 pure heuristics (0-100 int each): `bus_factor_score` (k-at-50% contribution share), `momentum_score` (commits + star delta over 90 days), `health_score` (archived / license / issue & fork ratios), `readme_quality_score` (length + heading + code + link + install keyword). Graceful on malformed input — never raises.
- **`mentions/`** — 6 Tier-A platform adapters: `hn` (Algolia HN Search), `reddit` (`/search.json`), `stackoverflow` (StackExchange API 2.3), `devto` (dev.to articles + client-side slug filter), `arxiv` (Atom XML, `xml.etree`), `pwc` (Papers With Code). Every adapter: common contract (never raise, return `[]` on any error, normalize to `ExternalMention`, cache hit/miss via SQLite). `ALL_SOURCES` registry for iteration.
- **`semantic.py`** — Tier-B generic web search. Takes an injected `web_search_fn` (matches `local_web_search` MCP signature), composes `(site:lobste.rs OR site:substack.com …) "owner/repo"` queries, filters hits to an allowlist of hosts (Lobsters, Substack, Medium, Product Hunt, Bluesky, LinkedIn). Graceful degradation when `web_search_fn` is None.
- **`trending.py`** — `fetch_trending(since, language, spoken_language_code)` scrapes github.com/trending (no public API). Dual parser: BeautifulSoup preferred, regex fallback when bs4 unavailable (same optional-bs4 pattern as `video_discovery.py`). Returns `list[TrendingRepo]`. Browser User-Agent required — GitHub blocks naked urllib.
- **`synthesis.py`** — populated report → `trust.overall` + `trust.rationale` + `verdict_markdown`. Dependency-injected `local_llm_fn` (qwen3:4b fast, qwen3.5:27b on `deep=True`). Robust JSON extraction via brace-counter (qwen sometimes wraps its output in prose or code fences). Heuristic fallback (sub-score weighted average) when the LLM is unreachable or returns unparseable output.
- **`schemas.py`** — 7 stdlib dataclasses: `GithubReport`, `RepoTrustScore`, `ContributorInfo`, `ForkInfo`, `ExternalMention`, `SecurityAdvisory` (GHSA), `TrendingRepo`. No Pydantic — matches scraperx core discipline. Full JSON serialization via `to_dict()`.

### Added — CLI

- **`scraperx github OWNER/REPO [--json] [--deep] [--no-mentions] [--no-cache]`** — produces markdown trust report (or JSON dump with `--json`). Accepts shorthand `owner/repo`, full URL, `.git` suffix, SSH form, or sub-path URLs. Invalid URL → exit 2 with stderr message.
- **`scraperx trending [--since daily|weekly|monthly] [--lang python] [--spoken en] [--limit 25] [--json]`** — lists github.com/trending. Defaults to daily + all languages (per Q2 handoff decision).

### Added — SQLite cache

- **3 new tables** in `social_db.py` (share the existing `~/.scraperx/social.db`): `github_repo_cache` (composite key `(full_name, kind)`, per-kind TTL: repo 24h, commits 6h, etc.), `github_fork_cache` (6h TTL), `github_mentions_cache` (4h TTL). Composite-kind design means one table covers repo / contributors / commits / releases / readme / workflows / issues / advisories without schema churn.
- **New SocialDB methods**: `save_repo_cache`/`get_repo_cache`, `save_fork_cache`/`get_fork_cache`, `save_mentions_cache`/`get_mentions_cache`, `purge_expired_github_cache`. Query-hash normalisation so `"Yt-Dlp"` and `"  yt-dlp  "` collide. Empty results NOT cached — lets transient errors retry next call.

### Added — top-level exports

- **`scraperx` package** re-exports: `GithubAnalyzer`, `GithubReport`, `InvalidRepoUrlError`, `analyze_github_repo`, `parse_github_repo_url`.

### Added — Tests

- **236 new tests** covering: URL parsing across 6 shapes, schema round-trip, SQLite cache (hit/miss/TTL/purge/case-insensitivity), GitHub REST (auth/404/403-rate-limit/URLError/invalid-JSON/pre-flight), scoring (34 parametrized heuristic cases), mention adapters (happy + error + cache per platform), semantic layer (graceful degradation + site filter + subdomain acceptance), trending (dual-parser + URL building), synthesis (JSON extraction + heuristic fallback + LLM happy + 5 error paths), CLI end-to-end (argv dispatch + flags + `__main__` routing), full-pipeline e2e integration (happy + partial-failure + 404-short-circuit + skip-mentions). Total suite: **441 passing, 0 ruff warnings**.

### Changed

- **`pyproject.toml`**: `description` extended to mention GitHub analyzer; `keywords` +5 entries.
- **`README.md`**: new top-level feature section (see below).

## [Unreleased-prior-to-1.4.0]

### Fixed
- **`VimeoScraper.get_metadata()` — fallback to player config when oEmbed 404s.** Vimeo's oEmbed endpoint has been unreliable since late 2025 (returns 404 on live queries even for public videos). `get_metadata` now tries oEmbed first and transparently falls back to `player.vimeo.com/video/{id}/config` for durable metadata (title, author, duration, thumbnail). Result dict now includes a `source` field (`"oembed"` | `"player_config"`). Only raises if BOTH endpoints fail.

## [1.3.0] — 2026-04-17

Major feature release: Vimeo, video discovery across 6 providers, perceptual-hash impersonation detection, and formal thread authenticity verification.

### Added

- **Tweet dataclass +21 fields**: `is_reply`, `in_reply_to_tweet_id`, `in_reply_to_handle`, `in_reply_to_author_id`, `is_quote`, `conversation_id`, `created_at`, `created_timestamp`, `lang`, `possibly_sensitive`, `source_client`, `is_note_tweet`, `is_community_note_marked`, `author_verified`, `author_verified_type`, `author_affiliation`, `author_followers`, `author_following`, `author_joined`, `author_protected`, `is_pinned`. All surfaced from data FxTwitter / vxTwitter / Twitter syndication already returned but scraperx previously dropped.
- **`authenticity.py`** — new module. `ThreadAuthenticity` dataclass + `check_thread_authenticity(thread)` function implementing the formal 4-property verification (`same_conversation`, `single_author` by numeric `author_id` not handle, `chronological`, `no_interpolation`) with graceful degradation when fields are missing. Advisory `has_branches` and `root_deleted` flags.
- **`avatar_matcher.py`** — new module. `AvatarMatcher` class with perceptual hash (pHash 8×8 via `imagehash`), SSRF-safe fetch (`pbs.twimg.com` host allowlist, 2MB size cap, `image/*` content-type check), SQLite cache with 30-day TTL. Graceful fallback to content SHA256 when `imagehash` not installed.
- **`VerifiedAvatarRegistry`** — rolling window of last 5 avatar hashes per handle, tolerates intentional avatar changes. `check_impersonation()` returns `(is_match, best_hamming_distance, matched_handle)`. Cross-handle match exposes impersonation signal (suspicious handle wearing verified account's avatar).
- **`vimeo_scraper.py`** — new module. `VimeoScraper` mirroring `YouTubeScraper` API: `get_metadata(url)` via Vimeo oEmbed, `get_transcript(url, force_whisper=, max_duration_minutes=, referer=)` via `player.vimeo.com/video/{id}/config` JSON — uses creator-uploaded `text_tracks` VTT when available, falls back to yt-dlp audio + `faster-whisper` / `whisper` CLI. Supports embed-domain-locked videos via `referer=` kwarg.
- **`video_discovery.py`** — new module. `discover_videos(page_url, html=None)` scans arbitrary webpages for embedded videos across 6 providers (YouTube, Vimeo, Wistia, JWPlayer, Brightcove, HTML5). Detects iframes, `og:video` meta, JSON-LD `VideoObject`, Wistia JS div-embeds. Optional BeautifulSoup; falls back to regex. Deduplicates by `(provider, id)`.
- **`fetch_any_video_transcript(url_or_page)`** — top-level dispatcher. Direct video URL → appropriate scraper; generic webpage → `discover_videos` + recurse.
- **CLI**: auto-detects `vimeo.com` URLs and routes to `VimeoScraper`. New `scraperx discover URL` subcommand prints detected video embeds.
- **Optional extras** in `pyproject.toml`: `[vision]` (imagehash, Pillow) and `[video-discovery]` (beautifulsoup4).

### Changed

- `impersonation.check_impersonation()` gained optional `avatar_matcher=None` kwarg. Backward compatible — default `None` preserves the legacy URL-string comparison.
- Exports in `scraperx/__init__.py`: 14 new names added to `__all__`.

### Fixed

- Version drift: `scraperx/__init__.py::__version__` and `pyproject.toml::version` now both report `1.3.0` (previously `1.2.0` vs `1.0.0` — likely a half-skipped bump).

### Tests

- 212 tests passing, zero regressions across all 3 feature additions. All new code paths are covered by existing integration + smoke tests; dedicated unit tests for the new modules are tracked for a follow-up release.

## [1.2.0] and earlier

Older history — see `git log` for pre-1.3.0 details. Highlights:

- **1.2.0** — stable fallback chain (FxTwitter → vxTwitter → yt-dlp → oEmbed), profile scraping, thread reconstruction (walk-up + syndication walk-down), YouTube transcription
- **1.1.x** — added profile + thread modules; token extraction
- **1.0.0** — initial public release: X/Twitter tweet scraping, YouTube transcription

[Unreleased]: https://github.com/prezis/scraperx/compare/v1.3.0...HEAD
[1.3.0]: https://github.com/prezis/scraperx/compare/v1.2.0...v1.3.0
