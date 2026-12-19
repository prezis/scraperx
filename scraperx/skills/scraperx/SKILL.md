---
name: scraperx
description: Read public X/Twitter, Reddit, Bluesky and Telegram posts, Pump.fun profiles, wallet links, caller rankings and callouts, web pages, video transcripts, research papers, market identifiers across brokers, prop firms and xStocks, Binance Spot candles and GitHub repositories, files and organization listings. Use the scraperx CLI for public searches, timelines, comments and profiles without logging in. Triggers include "find posts about", "Reddit comments", "sprawdź nick i wallet na Pump.fun", "ranking callerów", "kiedy był callout", "co piszą na X", and links to x.com, reddit.com or t.me.
---

# ScraperX public readers

**Never log in.** No route below uses an X, Reddit, Bluesky or Telegram account of the user. Public relays (FxTwitter, Nitter
instances, redlib mirrors, the Arctic Shift archive, Bluesky's public AppView, Telegram's web preview) do the access. Do not suggest
account-backed tools (twscrape, Telethon, cookies) unless the user asks for that risk explicitly.

## 0. Run the routed command first

For Pump.fun use only public identifiers. Never submit private keys, seed phrases, credentials or
confidential lists. If the user supplied a saved board, parse it offline with `pump-board --html`.

Go straight to the command in the table below; do not start with a diagnosis. Only if that command fails because
scraperx itself is missing (`command not found`, `ModuleNotFoundError: scraperx`), stop and give the user both the
install lines and the exact command you were going to run (do not install packages yourself unless the user asks):

```bash
python -m pip install "prezis-scraperx[stealth] @ git+https://github.com/prezis/scraperx.git@main"
scrapling install          # the patched Chromium for walled sites and Reddit mirrors
```

Use a clean Python 3.10+ environment. The base install is `python -m pip install "prezis-scraperx @ git+https://github.com/prezis/scraperx.git@main"`. The distribution named `scraperx` on PyPI belongs to a different project. Keep the CLI and import name `scraperx`.

`scraperx doctor` is for a broken install, not a first step. Pump commands already emit JSON. For other readers, check `--help` for `--json` support.

## 1. Which command for which question

| question | command | route (first → fallback) |
|---|---|---|
| Pump.fun profile by nickname or full wallet | `scraperx pumpfun --exact <public-name-or-address>` | King of the Pump, forward and reverse lookup |
| Compare with a known public address | `scraperx pumpfun --exact <name> --expect <address>` | local comparison after lookup |
| Explore similar Pump.fun names | `scraperx pumpfun <fragment>` | review each candidate separately |
| Pump.fun callers and buyer results | `scraperx pumpfun --top 5 --window monthly` | daily, weekly (default) or monthly, top 1–10, optional `--csv` |
| Recent Pump.fun callouts | `scraperx pump-posts` | The Board, partial snapshot only |
| Find index codes across brokers or platforms | `scraperx market-map "S&P 500" --json` | Use `--list` for coverage, `--related` for the underlying family, `--broker` or `--platform` for the destination. |
| Verify a new broker or prop ticker | `scraperx market-map FTMO:US500.cash --json` | Use the exact prefix. Supported directories include FTMO, XTB, TOPSTEP, THE5ERS (futures) and THE5ERS_CFD (indices). |
| Identify tokenized stocks and ETFs | `scraperx market-map XSTOCKS:NVDAx --json` | Verify the underlying. Bare SPYx is ambiguous with AMEX:SPYX. |
| Check whether two tickers identify the same listing | `scraperx market-map XTB:US500 --compare PEPPERSTONE:US500 --json` | Keep distinct providers, contracts, delayed flags and sessions separate. Check ambiguous codes before selecting a venue. |
| Inspect one Binance Spot candle | `scraperx spot-bar BINANCE:BTCUSDT --interval 1h --json` | Public Binance Spot. Defaults to the last closed candle. Use `--current` only for a provisional snapshot. |
| Verify an authorized OHLCV reference | `scraperx spot-bar BINANCE:BTCUSDT --at 2024-01-01T00:00:00Z --interval 1h --expect O H L C V --json` | Replace the placeholders with exact decimal values. Match venue, UTC open, interval and base volume first. Exit 1 means a difference, 2 is inconclusive. |
| Check a TradingView ticker and exchange when automated access is authorized | `scraperx tv-resolve NASDAQ:AAPL --json` | Optional `tv-resolve` extra. A qualified ticker fixes the exchange. Use `market-map` for ambiguous or unsupported names. Treat `unavailable` as inconclusive. |
| Check ranking display | `scraperx pump-board --html board.html` or `scraperx pump-board --render weekly` | Scrapling parser, live rendering additionally requires Playwright and Chromium |
| X posts by words, `#tag`, `"phrase"`, `from:user`, `since:` | `scraperx search '#tag "phrase"' -n 20 [--time d\|w\|m\|y]` | Desearch (key) → Brave (key) → **Nitter search RSS** (no key) → DuckDuckGo |
| an X account's posts | `scraperx x user <handle> -n 40 [--no-reposts] [--replies]` | FxTwitter v2 → Nitter user RSS |
| replies under an X post | `scraperx x replies <post url> -n 50` | FxTwitter v2 conversation |
| trending on X | `scraperx x trends` | FxTwitter v2 |
| one X post, thread, profile | `scraperx <post url>` / `scraperx <post url> --thread` / `scraperx @handle` | FxTwitter → vxTwitter → yt-dlp → oEmbed |
| Reddit: search all / one subreddit | `scraperx reddit search <q> [--sub <s>] [--sort new] [-n 50]` | old.reddit JSON → redlib mirrors → stealth browser (on reddit, then on mirrors) |
| Reddit: subreddit listing, a thread | `scraperx reddit sub <s> --sort new`, `scraperx reddit thread <url>` | same ladder |
| Reddit: words inside COMMENTS | `scraperx reddit comments <text> --sub <s>` (or `--author <u>`) | Arctic Shift archive |
| Reddit: what a user posts and comments | `scraperx reddit user <name>` | Arctic Shift archive |
| Telegram public channel | `scraperx telegram posts <ch> -n 40`, `telegram search <ch> <q>`, `telegram info <ch>` | t.me/s/ web preview |
| Bluesky: posts by words, an account's posts, a thread, a profile | `scraperx bluesky search <q> [--sort latest\|top]`, `bluesky user <handle> [--no-reposts]`, `bluesky thread <post url>`, `bluesky profile <handle>` | public AppView (search: first page only, up to 100 posts) |
| YouTube / Vimeo transcript | `scraperx <video url>` | captions → whisper |
| GitHub repository report | `scraperx github <owner/repo> --json` | Use a score only with `status=ok` and non-null `trust`. A deep link still gives a repository report. |
| Read a public GitHub file | `scraperx github --file "<blob-url>" --lines 1-5 --json` | Cite the permalink, commit and line numbers. Use `--ref feature/docs` for a slash in a branch name. |
| List public repositories of an organization | `scraperx github --org <login> --json` | Require `complete=true`. Inspect `reason` and page count if the listing is partial. |
| papers on a topic (classic pre-2010 algorithm papers too), a citation check, a paper's full text | `scraperx papers search "<q>" --before 2010 [-n 10] [--abstract]`, `scraperx papers cite "<title>"`, `scraperx papers read <doi\|arXiv id\|title>` | OpenAlex + Crossref + arXiv + Semantic Scholar (merged, most cited first); read: OpenAlex / S2 open-access PDF → pdftotext |

Keys are optional: `SCRAPERX_DESEARCH_API_KEY` (Desearch X search, full posts) and `SCRAPERX_BRAVE_API_KEY` (Brave web
search) only change the first steps of X search. Everything else needs no key.

Python API, same routes: `scraperx.search_tweets`, `scraperx.x_timeline.get_user_tweets` / `get_replies`,
`scraperx.search_reddit` / `search_subreddit` / `get_reddit_thread`, `scraperx.reddit_archive.search_comments` /
`user_history`, `scraperx.get_telegram_posts`, `scraperx.search_bluesky` / `get_bluesky_posts`, `scraperx.smart_fetch` /
`fetch_markdown` / `fetch_stealth` for any page.

## 2. Read the answer correctly

### Pump.fun

- Report the source and timestamps. For profile attribution require `exact_match=true`,
  `status=consistent` and a full `wallet`. A similar name can pass its own reverse check.
  Never promote `candidate_wallet`, a mismatch or a conflicting record. The index cannot
  prove wallet ownership. Preserve address case. Inspect each row, even on exit code 0.
- For rankings give the period, call count, `twoX` percentage and median when present.
  Distinguish buyer PnL at 1, 4 and 24 hours from the caller's trading profit. Keep missing
  fields unknown. The rendered buyer column can mix horizons. Prefer the JSON fields.
- In a post, `mint` identifies the token. `called_ms` dates publication and `observed_ms` dates
  the sample. No stable author ID is available. A nickname match alone cannot prove authorship.
- Respect refusals and rate limits. Do not switch to a browser to bypass denied API access.

### GitHub

- Use the scope the user asked for. `--file` takes a public blob URL and checks the file at a pinned
  revision. Omit `--lines` to read the whole file or respect a line anchor. The limit is 1 MiB of UTF-8 text.
- `--org` and `--file` use anonymous requests. Exit 1 means missing or inaccessible. Exit 2 means
  invalid input. Exit 3 means unavailable or partial. Treat a missing score as unknown.
- Use `--per-page` and `--max-pages` for an organization listing. Report any truncation.

### Market identifiers

- Start with `market-map PROVIDER:TICKER --json`. On a miss ScraperX checks public directories
  without AI or login. Check `status`, `checks`, source links and `verified_at`. Use `--refresh` for
  a fresh check of a dynamic ticker or `--offline` for built-ins and unexpired local results.
  Directories expire after 24 hours and refresh on demand.
- Require `exact` before identifying a listing. Preserve provider, product type and punctuation.
  Never infer identity from a shared family or from a suffix alone. Treat `partial`, `unavailable`
  and provider conflicts as inconclusive. Missing coverage cannot prove delisting.
- Separate tokenized certificates (`XSTOCKS:SPYx`), ETFs (`AMEX:SPY`), crypto benchmarks
  (`COINDESK:CD20`, `NASDAQ_INDEX:NCI`), market cap and dominance. Only use a populated
  `tv_symbol` to select a TradingView chart.

### Other readers

- Every item carries its source (`source_method` / `tier`); quote it with the numbers.
- **Reddit archive scores are archive-time**: an item younger than ~36 h shows 0 or 1. `score_as_of` says when a number
  was read; never rank archive and live scores together without it.
- **Pinned posts** (`stickied`) sit on top of Reddit listings, even with `--sort new`.
- **Nitter hits carry no counts**; scraperx re-reads them through FxTwitter for likes and views (`nitter+fxtwitter`),
  a post it cannot re-read stays `nitter`.
- **X timelines mix in reposts**: `reposted_by` marks them; `--no-reposts` keeps the account's own posts.
- **Telegram counts are Telegram's rounded display values** ("1.61M"); the raw text is kept beside the number.
- Reddit through the stealth browser takes ~10 s per page of 25 posts; `-n 50` means two pages.

## 3. When a route fails

1. Read the error: scraperx names each instance or tier it tried and why (HTTP code, `block page: cloudflare_challenge`).
2. Nitter instances come and go. Pick healthy ones from https://status.d420.de/ and set
   `SCRAPERX_NITTER_INSTANCES=https://a,https://b`; no code change needed.
3. FxTwitter v2 answers intermittently; scraperx retries 5 times and falls back to Nitter for timelines.
4. Reddit's live tiers need the stealth browser (`prezis-scraperx[stealth]` + `scrapling install`) on hosts Reddit blocks.
   Some agent sandboxes refuse browser runs on bot-checked sites; then ask the user to run the command.
5. Do not route around a refusal by logging in, borrowing cookies or buying accounts.

Details, measurements and dates: the README of https://github.com/prezis/scraperx ("Reddit", "Telegram", "X without an
X account" sections). Keep this skill current with `scraperx skill install` after upgrading scraperx.
