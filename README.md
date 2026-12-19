# ScraperX

**Universal scraping + video intelligence, no API keys required.**

[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![CI](https://github.com/prezis/scraperx/actions/workflows/ci.yml/badge.svg)](https://github.com/prezis/scraperx/actions/workflows/ci.yml)
[![Version](https://img.shields.io/badge/version-1.14.0-informational.svg)](CHANGELOG.md)

ScraperX fetches social-media posts, transcribes videos, and verifies authenticity — without API keys or account credentials. Built on stdlib, with optional extras for perceptual image hashing, web scraping helpers, and GPU-accelerated speech-to-text.

> **Beta · 1.14.0 in the Git repository.** The [GitHub readers](#github-readers)
> distinguish repository reports, individual files and public organization listings.
> Check the [changelog](CHANGELOG.md) for changes since 1.13.0. Install from GitHub. No PyPI account is needed.

---

## What it does

- **[Pump.fun profiles, rankings and callouts](#pumpfun-profiles-rankings-and-callouts)** — cross-check public wallet links, compare caller statistics and inspect a sample of timestamped posts.
- **X / Twitter** — tweets, threads, profiles, search. Fallback chain (FxTwitter → vxTwitter → yt-dlp → oEmbed) keeps data flowing when any single endpoint breaks.
- **YouTube transcription** — auto-captions, with fallback to `faster-whisper` (GPU) or `whisper` (CLI).
- **Vimeo transcription** (NEW in 1.3.0) — `oembed` + player config + creator-uploaded VTT tracks, falling back to yt-dlp + whisper.
- **Video discovery** (NEW) — scan any webpage for embedded videos across 6 providers (YouTube, Vimeo, Wistia, JWPlayer, Brightcove, HTML5).
- **Thread authenticity** (NEW) — formal 4-property check on a reconstructed thread: `same_conversation`, `single_author` (numeric ID), `chronological`, `no_interpolation`.
- **Impersonation detection** (NEW) — perceptual-hash avatar matcher (pHash 8×8) with SQLite cache + rolling-window registry. Catches scammers who re-upload a victim's avatar under a typosquat handle.
- **Scam content detection** — crypto-giveaway phrases, wallet addresses, shortener domains, emoji spam.
- **Token extraction** — `$CASHTAG` mentions + known Solana tokens.
- **GitHub readers** — inspect public files, list organization repositories or analyze an accessible `owner/repo` for a 0–100 trust verdict with 3-bullet rationale, community mention aggregation across HN / Reddit / StackOverflow / dev.to / arXiv / Papers With Code, notable forks, security advisories (GHSA), and sub-scores for bus factor / momentum / health / README quality. Optional LLM synthesis via local GPU.
- **GitHub trending** (NEW in 1.4.0) — `scraperx trending` lists github.com/trending for daily / weekly / monthly windows with language filters.
- **SQLite persistence** — tweets, profiles, mentions, avatar hashes, search cache, GitHub repo/fork/mention caches with per-kind TTL.

Why no API keys? The official APIs are expensive, rate-limited, and unstable. ScraperX leans on public endpoints (oEmbed, FxTwitter, vxTwitter, syndication, yt-dlp) with no auth wall.

---

## Install

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install "prezis-scraperx @ git+https://github.com/prezis/scraperx.git@main"
scraperx --help
```

Use Python 3.10 or later. On Windows activate with `.venv\Scripts\Activate.ps1`.
The distribution is `prezis-scraperx`. The CLI and Python import remain `scraperx`.
The PyPI name `scraperx` belongs to another project. Use a fresh virtual
environment to avoid mixing the two packages or an older editable install.

The command above needs Git and follows the latest `main`. For a reproducible install,
replace `@main` with `@` followed by a reviewed full commit SHA.

Or clone + editable:

```bash
git clone https://github.com/prezis/scraperx.git
cd scraperx
pip install -e .
```

### Optional extras

| Extra | Installs | Enables |
|---|---|---|
| `[vision]` | `imagehash>=4.3.2`, `Pillow>=12.2.0` | Perceptual-hash avatar matching (falls back to SHA256 when absent) |
| `[video-discovery]` | `beautifulsoup4>=4.14.3` | More robust HTML parsing for `discover_videos` |
| `[whisper]` | `faster-whisper>=1.2.1` | GPU-accelerated transcription (4× faster than openai-whisper on CPU) |
| `[tv-resolve]` | `tradingview-datafeed==2.1.1` | Optional TradingView exchange lookup and local cache |
| `[twscrape]` | `twscrape>=0.17.0` | Optional account-backed twscrape backend |
| `[stealth]` | `scrapling[fetchers]>=0.4.12` | Cloudflare-Turnstile / Interstitial / JS-challenge bypass via patchright Chromium + browserforge fingerprints. Adds the `scrapling_stealth` cascade leg **and** persistent sessions (`stealth_profile=`). After install, run `scrapling install` to fetch the patched Chromium binary. Keep this current — a stale browser fingerprint is itself a detection signal. |

Combined install:

```bash
pip install "prezis-scraperx[vision,video-discovery,whisper] @ git+https://github.com/prezis/scraperx.git@main"
```

System tools (optional): `yt-dlp` for audio download on YouTube/Vimeo whisper path; `whisper` CLI as fallback when `faster-whisper` not installed.

### Use with Claude Code (the scraperx skill)

scraperx ships an Agent Skill (`scraperx/skills/scraperx/SKILL.md`, inside the package) that tells Claude which
scraperx command answers which question: X search and timelines, Reddit posts / comments / users, Telegram channels,
walled pages, transcripts. Without it an agent tends to say "can't search X without an account". Two ways in:

```bash
# A. from the installed package (any machine with scraperx):
scraperx skill install            # -> ~/.claude/skills/scraperx/SKILL.md   (--project DIR for one repo)
scraperx skill status             # installed? current with this scraperx?

# B. as a Claude Code plugin, straight from this repository (it is its own marketplace):
claude plugin marketplace add prezis/scraperx
claude plugin install scraperx@scraperx
```

The plugin brings the skill only; the commands it routes to come from the package, so install scraperx too
(`pip install "prezis-scraperx[stealth] @ git+https://github.com/prezis/scraperx.git@main"` then `scrapling install`). When
Claude Code is on the machine and the skill is missing or older than the installed scraperx, the CLI says so once a
day on stderr (`SCRAPERX_NO_SKILL_HINT=1` silences it), and `scraperx doctor` reports it. After upgrading scraperx,
run `scraperx skill install` again (plugin users: `claude plugin update scraperx@scraperx`).

The skill has an eval suite (`evals/`, run with `claude plugin eval`): six cases, one per route plus one unrelated coding
request that must not pull the skill in. Graders are deterministic (did the skill fire, did Claude run the routed
command). 2026-10-28, claude-sonnet-5, 3 runs per case and arm: every routing case 1.00 with the plugin and 0.00 without
it, the skill fired 15/15 times on routing prompts and 0/3 on the coding prompt; 2.63 USD for the whole suite. Run it on
a clean checkout (a virtualenv inside the plugin directory holds hard-linked files, which the eval refuses):

```bash
claude plugin eval . --allow-tools "Bash(scraperx *)" "Bash(python -m scraperx *)" --model claude-sonnet-5 --runs 3
```

---

## Quick start

### CLI

```bash
scraperx pumpfun --top 3 --window weekly        # public caller rankings
scraperx https://x.com/user/status/123456789       # scrape a tweet
scraperx https://x.com/user/status/123 --thread    # full thread
scraperx @elonmusk                                 # profile
scraperx search '#solana "wallet drained"' -n 10    # X search: Desearch / Brave if keyed, else Nitter RSS (no key)
scraperx x user solana -n 40 --no-reposts          # an account's posts (FxTwitter v2, no X account)
scraperx x replies https://x.com/user/status/123   # replies under a post
scraperx "https://youtube.com/watch?v=dQw4w9WgXcQ"   # Detect original language
scraperx "https://youtu.be/dQw4w9WgXcQ" --language en
scraperx https://vimeo.com/76979871                # Vimeo transcript
scraperx discover https://some-company.com/tour    # find embedded videos
```

### Python

```python
from scraperx import XScraper, VimeoScraper, discover_videos, check_thread_authenticity

scraper = XScraper()
tweet = scraper.get_tweet("https://x.com/user/status/1234567890")
print(f"{tweet.author_handle}: {tweet.text}")
print(f"  reply={tweet.is_reply}  quote={tweet.is_quote}")
print(f"  author verified={tweet.author_verified} ({tweet.author_verified_type})")
print(f"  joined={tweet.author_joined}  followers={tweet.author_followers}")

vimeo = VimeoScraper()
result = vimeo.get_transcript("https://vimeo.com/76979871")
print(result.transcript[:500])

refs = discover_videos("https://some-blog.example.com/post")
for v in refs:
    print(f"{v.provider}: {v.canonical_url}")
```

---

## Architecture

```
                              URL or @handle or query
                                      │
                                      ▼
                          ┌───────────────────────────┐
                          │   __main__.py CLI router  │
                          └───────────────────────────┘
            ┌────────┬─────────┬─────────┬─────────┬──────────┬──────────┐
            ▼        ▼         ▼         ▼         ▼          ▼          ▼
         Tweet   Profile    Thread   YouTube    Vimeo    Discover    Search
            │        │         │         │         │          │          │
       scraper.py profile thread.py yt_sc..  vimeo_sc..  disco...  search.py
            │        │         │         │         │          │          │
       Fallback Fx+synd   walk up  captions   oEmbed +  regex+bs4  DDG+Fx
        chain   timeline  (Fx) +   → whisper  config     scan        enrich
       ┌──────┐            walk                JSON
       │ Fx   │            down                 │
       │ vx   │          (synd+DDG)             ▼
       │yt-dlp│                             text_tracks
       │oembed│                             → whisper
       └──────┘
                  \     │      /          \     /         │
                   ▼    ▼     ▼            ▼   ▼          │
                  ┌────────────────────────────┐          │
                  │   impersonation.py         │          │
                  │  • handle typosquat        │          │
                  │  • scam content regex      │          │
                  │  • AvatarMatcher (pHash)   │          │
                  │  • VerifiedAvatarRegistry  │          │
                  └────────────────────────────┘          │
                                │                         │
                                ▼                         │
                       ┌──────────────────┐               │
                       │  authenticity.py │               │
                       │  4-property check│               │
                       └──────────────────┘               │
                                │                         │
                                ▼                         ▼
                        ┌──────────────────────────────────┐
                        │  social_db.py (SQLite)           │
                        │  tweets · profiles · mentions    │
                        │  avatar_hash · verified_avatars  │
                        └──────────────────────────────────┘
```

---

## Feature guide

### 1. Tweet scraping — 21 new fields in 1.3.0

```python
from scraperx import XScraper

scraper = XScraper()
t = scraper.get_tweet("https://x.com/user/status/123")

# Core (existed pre-1.3.0)
t.id, t.text, t.author_handle, t.likes, t.retweets, t.views, t.media_urls, t.quoted_tweet

# NEW — reply/quote/thread context
t.is_reply, t.in_reply_to_tweet_id, t.in_reply_to_handle, t.in_reply_to_author_id
t.is_quote, t.conversation_id

# NEW — temporal + locale
t.created_at, t.created_timestamp, t.lang, t.possibly_sensitive, t.source_client

# NEW — community/note flags
t.is_note_tweet, t.is_community_note_marked

# NEW — author trust signals
t.author_verified, t.author_verified_type  # "blue" | "business" | "government"
t.author_affiliation  # org-linked badge dict
t.author_followers, t.author_following
t.author_joined       # RFC 2822 — account age, strong scam signal
t.author_protected, t.is_pinned
```

All backward compatible — every new field has a safe default.

### 2. Thread reconstruction + authenticity

```python
from scraperx import get_thread, check_thread_authenticity

thread = get_thread("https://x.com/user/status/123456")
for t in thread.all_tweets:
    print(t.text)

auth = check_thread_authenticity(thread)
print(f"Authentic: {auth.is_authentic}")
print(f"  same conversation: {auth.same_conversation}")
print(f"  single author:     {auth.single_author}")
print(f"  chronological:     {auth.chronological}")
print(f"  no interpolation:  {auth.no_interpolation}")
if auth.reasons:
    for r in auth.reasons:
        print(f"  ↳ {r}")
```

**Formal authenticity properties:**
1. `same_conversation` — all tweets share the root's `conversation_id`
2. `single_author` — all tweets share the root's numeric `author_id` (handles are mutable; IDs are not)
3. `chronological` — `created_timestamp` non-decreasing along the reply chain
4. `no_interpolation` — every `in_reply_to_tweet_id` resolves within the thread set

**Advisory flags:** `has_branches` (author replied twice to the same parent — path, not tree), `root_deleted` (conversation_id set but root content missing).

**Graceful degradation** when the API omits a field: `missing_fields` tells you why, and the checker falls back (`author_handle` if numeric ID missing; tweet-ID ordering if timestamps missing).

### 3. Impersonation detection — perceptual avatar hashing

Scammers copy a verified account's avatar and re-upload it — different URL, same pixels. URL-string comparison is useless. `AvatarMatcher` uses pHash 8×8 (64-bit perceptual hash via DCT) with Hamming-distance thresholds.

```python
from scraperx import AvatarMatcher, VerifiedAvatarRegistry

matcher = AvatarMatcher()
registry = VerifiedAvatarRegistry()

# Seed the registry with known-good avatars
registry.record_avatar("elonmusk", "https://pbs.twimg.com/profile_images/...", matcher)

# A reply from @elonmuskk (typosquat) claiming to be Elon
is_match, hamming, matched = registry.check_impersonation(
    claimed_handle="elonmuskk",
    avatar_url="https://pbs.twimg.com/profile_images/NEW_URL.jpg",
    matcher=matcher,
)

if not is_match and matched and matched != "elonmuskk":
    print(f"IMPERSONATION: @elonmuskk sporting @{matched}'s avatar (hamming={hamming})")
```

**Hamming thresholds** (64-bit pHash):

| Distance | Interpretation |
|---|---|
| ≤ 6 bits | near-certain same image (re-upload + light JPEG) |
| 7–12 bits | same image modified (border/overlay/tint) — **flag** |
| 13–20 bits | ambiguous, needs tiebreaker |
| > 20 bits | different images |

Default threshold `10`. Caches hashes in SQLite with 30-day TTL. Rolling window of 5 hashes per handle tolerates intentional avatar changes.

**Safety:** host allowlist (`pbs.twimg.com`), 2MB size cap, `image/*` content-type check — no SSRF.

**Without `[vision]` extra:** degrades to content-SHA256 compare (byte-identical only). Fully opt-in.

### 4. YouTube + Vimeo transcription

```python
from scraperx import VimeoScraper
from scraperx.youtube_scraper import YouTubeScraper

# YouTube
yt = YouTubeScraper()
res = yt.get_transcript("https://youtube.com/watch?v=dQw4w9WgXcQ")
print(res.transcript[:500])

# Vimeo
vm = VimeoScraper()
res = vm.get_transcript("https://vimeo.com/76979871")
print(f"{res.title} / {res.author} / {res.duration_seconds}s")
print(f"method: {res.transcript_method}")   # text_tracks | whisper_faster | whisper_cli
print(res.transcript[:500])

# Embed-domain-locked Vimeo — pass the embedder URL as referer
res = vm.get_transcript(
    "https://player.vimeo.com/video/123456",
    referer="https://some-company.com/product-tour",
)
```

YouTube defaults to `language="auto"`. ScraperX selects the original caption track from yt-dlp metadata. If it cannot identify one reliably, or the chosen track is unavailable, it falls back to speech recognition with `faster-whisper` or the `whisper` CLI. Install a Whisper backend for that fallback. Use `YouTubeScraper(language="pl")` or `--language pl` to choose Polish captions and set the expected spoken language for Whisper. Whisper transcribes the audio without translating it.

### 4b. Silent video transcription — frame OCR for audio-less videos

Videos with no audio track (screen recordings, silent TUI demos) can't be transcribed by Whisper — `transcribe_silent_video` fills the gap by sampling frames and running tesseract OCR.

```python
from scraperx import transcribe_silent_video

result = transcribe_silent_video("https://x.com/gitlawb/status/2055992174358274431", n_frames=6)
print(result.full_text)        # timestamped on-screen text
print(result.has_audio)        # False = confirms silent path was correct
```

Requires the `tesseract` system binary (`apt install tesseract-ocr` or `brew install tesseract`) and the `[silent-video]` extra (`pip install 'prezis-scraperx[silent-video] @ git+https://github.com/prezis/scraperx.git@main'`).

### 5. Video discovery — scan any webpage

```python
from scraperx import discover_videos, fetch_any_video_transcript

refs = discover_videos("https://some-company.example.com/product")
for v in refs:
    print(f"{v.provider}: {v.canonical_url}  (embed: {v.embed_url})")

# Top-level dispatcher — direct URL or webpage, auto-routes
result = fetch_any_video_transcript("https://some-blog.com/post-with-vimeo-embed")
```

**Detects 6 provider patterns:**
- YouTube / youtube-nocookie iframes
- Vimeo iframes (incl. unlisted-with-hash `?h=abc`)
- Wistia iframes AND JS div-embeds (`<div class="wistia_embed wistia_async_...">`)
- JWPlayer (`cdn.jwplayer.com/players/...`)
- Brightcove (`players.brightcove.net/{acc}/{player}/index.html?videoId={id}`)
- HTML5 `<video>` / `<source>` / `og:video` meta / JSON-LD `VideoObject`

Deduplicates by `(provider, id)`. Works without `beautifulsoup4` (regex fallback). Returns `VideoRef` objects with `page_url` + `referer` for embed-locked downstream calls.

### GitHub readers

Use `scraperx github` with one of three scopes. A repository report covers
the repository as a whole. Passing a deep link keeps the requested target
and adds a warning. Use `--file` to read the file itself.

```bash
scraperx github psf/requests --no-mentions --no-cache --json
scraperx github --file 'https://github.com/psf/requests/blob/main/README.md#L1-L5' --json
scraperx github --org pallets --per-page 20 --max-pages 5 --json
```

| Scope | What to verify |
| --- | --- |
| `repository` | Require `status=ok` and a non-null `trust` before using the score. A real score of 0 is possible. `requested_target` preserves a link's subpath. A blob or tree URL also supplies `requested_ref` and `requested_path`. |
| `file` | ScraperX resolves the ref to `commit_sha`, reads that revision and checks its path, size and Git `blob_sha`. `url` is a permalink. Each entry in `lines` contains a one-based `number` and `text`. |
| `organization` | The result contains public repositories in name order, the count and the number of pages read. Require `complete=true` before treating it as a full listing. |

**Files.** Provide a GitHub blob URL for a UTF-8 text file up to 1 MiB.
Select an inclusive range with `--lines 3-8`, a single line with `--lines 3`
or use a GitHub line anchor. The flag takes precedence. Out-of-bounds ranges
fail explicitly. By default the first URL segment following `blob/` or `tree/`
is the ref. For a branch containing a slash, pass the full name with
`--ref feature/docs` or encode the slash as `%2F` in the URL. The ref must
match the link. A repository report keeps this information for context only.

**Organizations.** The default is 100 entries per page and a maximum of 20
pages. Set `--per-page` (1–100) and `--max-pages` (1–1000) to adjust this.
A limit, interrupted read or repeated entry can leave a partial result.
ScraperX retains verified entries and sets `complete=false` with a `reason`.
Public listings can change between requests.

**Exit codes.** Inspect the JSON status alongside the process exit code.

| Exit | Status | Meaning |
| --- | --- | --- |
| 0 | `ok` | The requested operation succeeded. Check warnings for optional metadata. |
| 1 | `not_found` | The requested resource was missing or inaccessible to the caller. |
| 2 | `invalid` or `invalid_range` | Invalid spec, arguments or line selection. Argument errors can print usage on stderr. |
| 3 | `unavailable` or `partial` | The source could not be verified or the list is incomplete. Check `reason`, including `rate_limited`. |

The file and organization readers use anonymous public GitHub REST requests.
They ignore `GITHUB_TOKEN` and skip the social cache, mention searches and
model calls. See GitHub's [contents API](https://docs.github.com/en/rest/repos/contents#get-repository-content),
[organization repository API](https://docs.github.com/en/rest/repos/repos#list-organization-repositories)
and [pagination guide](https://docs.github.com/en/rest/using-the-rest-api/using-pagination-in-the-rest-api).

#### Repository analysis

A successful report can include the following fields.

- 0–100 overall trust score with a one-line rationale
- 4 sub-scores: bus factor, momentum, health, README quality
- Community mentions across 6 dedicated platforms (HN, Reddit, StackOverflow, dev.to, arXiv, Papers With Code) + 6 generic sites via the Tier-B semantic layer (Lobsters, Medium, Bluesky, Product Hunt, Substack, LinkedIn)
- Notable forks (catches "community took over" signals)
- Security advisories (GHSA)
- 3-bullet verdict with inline `[n]` citations to the mentions list

#### CLI

```bash
# Markdown report
scraperx github yt-dlp/yt-dlp

# Full URL, JSON output
scraperx github https://github.com/rust-lang/rust --json

# Deep mode — qwen3.5:27b synthesis instead of qwen3:4b (slower, higher quality)
scraperx github yt-dlp/yt-dlp --deep

# Skip community mentions for a quick metadata-only check
scraperx github yt-dlp/yt-dlp --no-mentions

# Disable SQLite cache for this run
scraperx github yt-dlp/yt-dlp --no-cache

# Also: trending
scraperx trending                         # daily, all languages
scraperx trending --since weekly --lang python --limit 10
scraperx trending --json
```

#### Python

```python
from scraperx import GithubAnalyzer, analyze_github_repo

# One-shot — heuristic verdict (no LLM, no cache)
report = analyze_github_repo("yt-dlp/yt-dlp")
if report.trust is None:
    print(report.status, report.reason)
else:
    print(f"Trust {report.trust.overall}/100 — {report.trust.rationale}")

# With full wiring: cache + web-search + LLM synthesis
from scraperx import SocialDB

analyzer = GithubAnalyzer(
    github_token=None,           # or os.environ["GITHUB_TOKEN"] for 5000/h
    db=SocialDB(),               # SQLite cache, 4-24h TTL per kind
    web_search_fn=my_web_search, # Tier B — any local_web_search-compatible callable
    local_llm_fn=my_local_llm,   # qwen3:4b fast / qwen3.5:27b deep
)
report = analyzer.analyze_repo("https://github.com/rust-lang/rust", deep=True)

print(report.verdict_markdown)
for m in report.mentions:
    print(f"[{m.source}] {m.title} — {m.url}")
```

#### Authentication for repository analysis

Unauth by default — 60 requests per hour, enough for personal use. Set `GITHUB_TOKEN` env var to upgrade to 5000/h; the analyzer picks it up automatically. No config file, no prompt.

#### How it avoids API-key lock-in

- HN: Algolia HN Search (free, unauthed)
- Reddit: `/search.json` (free, unauthed, UA required)
- StackOverflow: StackExchange API 2.3 (free, unauthed, 300/day)
- dev.to: public `/api/articles` (free)
- arXiv: Atom XML export (free)
- Papers With Code: public v1 API (free)
- Trending: HTML scrape of github.com/trending (no API exists)
- GitHub REST: works unauthed at 60/h

#### Cache discipline

`SocialDB` caches repo metadata for 24h, commits/issues for 6h, mentions for 4h. Empty results are NOT cached — transient network errors can retry next call. All new tables share the existing `~/.scraperx/social.db` file.

---

### 6. Profile, search, token extraction

```python
from scraperx import get_profile, search_tweets, extract_token_mentions, SocialDB

p = get_profile("elonmusk")
print(f"{p.name} ({p.handle}): {p.followers:,} followers, verified={p.verified}")

results = search_tweets("Solana LP strategy", limit=5, time_filter="w")
for t in results:
    print(f"@{t.author_handle}: {t.text[:120]}")

# X without an X account (nothing of ours that X could ban):
#   search (keywords, #tag, "exact phrase", from:user, since:) - backend="auto" order:
#     1. Desearch X Search API  (key: SCRAPERX_DESEARCH_API_KEY; full posts, $0.15 per 1,000 posts)
#     2. Brave Search API       (key: SCRAPERX_BRAVE_API_KEY; finds URLs, FxTwitter fills them)
#     3. Nitter search RSS      (no key; public instances, ranked by their recorded success; FxTwitter adds likes/views)
#     4. DuckDuckGo HTML        (no key; bot-checks automated queries since 2026-10)
results = search_tweets('#solana "wallet drained"', limit=10, time_filter="w")   # works with no key at all
results = search_tweets("from:solana", limit=5, backend="nitter")

from scraperx.x_timeline import get_user_tweets, get_replies
timeline = get_user_tweets("solana", limit=40, include_reposts=False)   # FxTwitter v2, Nitter RSS as fallback
replies = get_replies("https://x.com/solana/status/2115454791921152210", limit=50)

mentions = extract_token_mentions("$SOL to the moon, $WIF looking strong")
for m in mentions:
    print(m.symbol, m.kind)  # ("SOL", "cashtag"), ("WIF", "cashtag")

with SocialDB() as db:
    db.save_tweet(results[0])
    buzz = db.get_token_buzz("SOL", hours=24)
    print(f"{buzz['mention_count']} mentions / {buzz['unique_authors']} authors")
```

### 7a. smart_fetch cascade — universal URL fetcher with Cloudflare bypass

```python
from scraperx import smart_fetch
result = smart_fetch("https://intel.arkm.com/explorer/entity/fomo")
print(result.mode_used, len(result.content), result.http_status)
```

**Cascade order (cheapest → most resilient):**

| # | Leg | Best for | Cost |
|---|---|---|---|
| 1 | `jina` | research articles, docs, news (clean markdown) | free, ~1s |
| 2 | `urllib` | static pages, JSON endpoints, RSS | free, <1s |
| 3 | `playwright` | JS-heavy SPAs, sites that 403 plain HTTP | ~5-15s |
| 4 | `scrapling_stealth` | **Cloudflare Turnstile, JS challenges, fingerprint walls** | ~30-90s, requires `[stealth]` extra |

The cascade tries each leg in order, recording per-leg failures in
`result.errors`, and returns as soon as one succeeds. SQLite-cached for 24h
in `~/.scraperx/social.db`. SSRF-guarded (blocks RFC1918 / loopback / link-local
hosts); pass `allow_private=True` for tests.

`scrapling_stealth` is opt-in (heavy patchright Chromium dep). When the dep is
missing, the leg surfaces `ScraplingNotAvailable` and the cascade records it as
a failure rather than crashing — install with `pip install 'prezis-scraperx[stealth] @ git+https://github.com/prezis/scraperx.git@main'`
followed by `scrapling install`.

### Find a market across brokers and platforms

`market-map` groups instruments by exposure while keeping each provider and
product separate. Built-in entries work offline. For an unknown ticker the
command checks supported public instrument directories automatically. Specify
the provider to limit requests and avoid collisions. No credentials, AI calls,
trading accounts or paid data feeds are needed.

```bash
scraperx market-map --list
scraperx market-map "S&P 500"
scraperx market-map US500 --broker XTB
scraperx market-map '^GSPC' --related --platform tradingview --kind index
scraperx market-map 'CME_MINI:ES1!' --compare PEPPERSTONE:US500 --json
scraperx market-map FTMO:US500.cash
scraperx market-map TOPSTEP:MES --compare THE5ERS:ESFUT
scraperx market-map THE5ERS_CFD:SP500 --refresh
scraperx market-map XSTOCKS:SPYx --compare AMEX:SPY --json
scraperx market-map NVDAx --json
scraperx market-map XSTOCKS:NVDAx --offline
scraperx market-map --list --kind crypto_index
```

- **Index names** show a family. `SP500` is a name and also a broker ticker.
  Use `VANTAGE:SP500` to select that specific CFD. `NASDAQ` alone can mean
  either the Nasdaq-100 or the Nasdaq Composite.
- **Tickers** keep their provider and punctuation. `US500` has several
  providers. `BLACKBULL:US500.F` and `BLACKBULL:US500` are separate products.
  Use `--related` to see the full family before filtering. Unknown suffixes
  are never silently stripped.
- **Identifiers** use `PROVIDER:TICKER` within this catalog. The local prefixes
  `XTB`, `XM`, `OANDA_API`, `YAHOO` and `CME_ROOT` mark other namespaces.
  Only records with a populated `tv_symbol` identify TradingView instruments.
  A root such as `ES` is a product code. A continuous series such as `ES1!`
  is distinct from a dated futures contract. The catalog counts roots as
  entries and counts ticker spellings once across providers.
- **Comparison** returns `same_identifier`, `delivery_variant`, `related`,
  `different`, `ambiguous` or `unknown`. Related listings can have different
  prices, sessions, contract rolls, volume definitions and currencies.
  A recognized delayed feed retains its full input identifier. An unmarked
  identifier gives no guarantee of real-time data.
- **Automation** should require `status=exact` for one listing. Exit 0 includes
  families and ambiguous choices. Exit 1 means no match in the selected
  coverage. Exit 2 includes an unavailable source, partial results, invalid
  arguments or an inconclusive comparison. See `checks` for each provider.

#### What the catalog learns

| Prefix | Public source and scope |
| --- | --- |
| `FTMO` | [FTMO](https://ftmo.com/en/symbols/) global instrument specifications, including FX and CFDs |
| `TOPSTEP` | [Topstep](https://help.topstep.com/en/articles/8284206-when-and-what-products-can-i-trade) futures product codes |
| `THE5ERS` | [The5ers futures](https://the5ers.com/futures-faqs/trading-instruments/) roots and continuous aliases |
| `THE5ERS_CFD` | [The5ers specifications](https://the5ers.com/asset-specifications/) index CFDs |
| `XTB` | [XTB international](https://www.xtb.com/int/indices) featured index CFDs |
| `XSTOCKS` | [Kraken tokenized USD pairs](https://api.kraken.com/0/public/AssetPairs?aclass_base=tokenized_asset) checked against the issuer's symbol, underlying, ISINs, trading status and network metadata |

Other providers such as XM and Pepperstone use the built-in list only.
Each directory is a subset of what a firm may offer. Missing from a public
list does not establish that an instrument is unavailable in your account.

Directories and confirmed entries stay in `~/.scraperx/market-catalog.sqlite3`.
Only an exact requested product can enter the confirmed list. JSON includes
`source` and a UTC `verified_at` for learned products. The timestamp uses
the directory snapshot, even if issuer verification happened later. Snapshots
also cache misses. After 24 hours the next lookup checks again. No background
process runs. Use `--refresh` to retry a dynamic ticker sooner. A changed
identity produces `conflict` and stays excluded until the original identity
can be verified. A failed check never renews a record. `--list`, `--offline`
and `SCRAPERX_MARKET_OFFLINE=1` use only built-ins and unexpired entries.
The environment setting governs market discovery only. TradingView probes
remain a separate operation.

[SPYx](https://assets.backed.fi/products/sp500-xstock) tracks the SPY ETF.
[NVDAx](https://assets.backed.fi/products/nvidia-xstock) tracks NVIDIA.
Both are tokenized tracker certificates. The ETF
[AMEX:SPYX](https://www.ssga.com/us/en/intermediary/etfs/state-street-spdr-sp-500-fossil-fuel-reserves-free-etf-spyx)
has a different underlying. Bare `SPYX` or `SPYx` stays ambiguous even offline.
Use `XSTOCKS:SPYx` or `AMEX:SPYX`. For crypto benchmarks see
`COINDESK:CD20` and `NASDAQ_INDEX:NCI`. Market capitalization (`CRYPTOCAP:TOTAL`)
and dominance (`CRYPTOCAP:BTC.D`) are separate metrics.

`tv-resolve` can populate the same catalog for explicit external prefixes
and distinctive spellings such as `NVDAx` or `US500.cash`. It will ask for
a TradingView exchange before treating those products as chart symbols.
Use an explicit venue for a stock such as `NASDAQ:NVDA`.

For example, [XTB describes US500](https://www.xtb.com/en/indices/us500)
as a futures-based CFD. [XM](https://www.xm.com/equity-indices) uses
`US500Cash`. [CME](https://www.cmegroup.com/articles/faqs/micro-e-mini-equity-index-futures-frequently-asked-questions.html)
distinguishes E-mini and Micro E-mini contracts. JSON entries include public
reference links. Contract availability varies by region and account. Check
the provider's current specification before relying on an identifier.

### Check a Binance Spot candle

Use `spot-bar` to inspect one ordinary UTC candle from the
[Binance public market data endpoint](https://developers.binance.com/docs/binance-spot-api-docs/faqs/market_data_only).
It needs only the standard library. It makes one read-only request without
credentials, a desktop app, a local cache or the optional TradingView client.

```bash
scraperx spot-bar BINANCE:BTCUSDT --interval 1h
scraperx spot-bar BINANCE:BTCUSDT --interval 5m --current --json
scraperx spot-bar BINANCE:BTCUSDT --interval 1h --at 2024-01-01T00:00:00Z --json
```

The default is the last closed hour. Choose a supported interval from
`--help`. Supply a qualified Binance Spot symbol. Futures, perpetuals and
other exchanges are out of scope. A current candle is provisional. Its close,
high, low and volume can change between observations. `observed_at` is the
HTTP response time. It does not measure the delay since the last trade.

For a reproducible comparison, use the **same** market, ordinary candle type,
interval, UTC opening time and base-asset volume. Use a reference you are
authorized to process. Pass the five decimal values in open, high, low, close,
volume order. They stay local. For example, with shell variables set to the
reference values for that hour:

```bash
scraperx spot-bar BINANCE:BTCUSDT --interval 1h --at 2024-01-01T00:00:00Z \
  --expect "$O" "$H" "$L" "$C" "$V" --json
```

- Exit 0 means a successful read (`ok`) or equality of all five fields (`match`).
- Exit 1 means `mismatch`. Each reported difference equals exchange value minus
  reference value. Decimal comparisons ignore trailing zeros and use no tolerance.
- Exit 2 means invalid arguments or an unavailable observation. Check the system
  clock, symbol and time. The command rejects unexpected candle boundaries,
  response clock skew over 15 seconds and inconsistent price ranges.

### TradingView symbol lookup

The optional `tv-resolve` command checks which exchange can supply a daily bar
for a ticker. For known index products it consults the offline catalog first.
For example, `SPX` selects `SP:SPX`, `ES1!` selects `CME_MINI:ES1!` and
`SPX500USD` selects `OANDA:SPX500USD`. For an ambiguous name such as `US500`,
choose a qualified TradingView ticker or one matching `--candidates` provider.
Other bare tickers follow the existing candidate order. A qualified
symbol such as `NASDAQ:AAPL` checks only that pair. A match confirms that a bar
was returned for the requested pair. The client constructs its label from the request.
A successful lookup cannot independently verify the upstream data source,
a unique listing or real-time market access.

Use a fresh virtual environment from a checkout. The distribution is
[`tradingview-datafeed`](https://pypi.org/project/tradingview-datafeed/2.1.1/)
and the import is `tvDatafeed`. Avoid installing multiple distributions that
write to this same module. The base installation has no market data dependency.

```bash
uv sync --locked --extra tv-resolve
uv run --no-sync scraperx tv-resolve --help
# Alternatively, in a separate pip environment
python -m pip install ".[tv-resolve]"
```

This third-party client is unofficial. Only use it with authorization for
the data access involved. [TradingView restricts automated data collection](https://www.tradingview.com/support/solutions/43000674726-why-is-my-account-banned-due-to-suspicious-activity/).
The automated tests use synthetic responses and need no account or live feed.
The [official TradingView MCP](https://www.tradingview.com/mcp/docs/) is a
separate product. Its [personal use exception](https://www.tradingview.com/policies/)
in section 27 covers that server. Do not assume it authorizes third-party
clients, automated collection, databases or trading systems.

For permitted use, `scraperx tv-resolve NASDAQ:AAPL --json` reports the pair and
attempted exchanges. `--strict` limits a bare ticker to one candidate.
`--no-cache` skips both reading and writing the local cache.

| Result | Exit | Cache |
|---|---|---|
| `resolved` or `cache_hit` | 0 | Seven days from the successful check |
| `empty_no_data` | 1 | Six hours for an explicitly empty frame |
| `not_found` | 1 | One day for an explicit negative response. Invalid inputs are never stored. |
| `ambiguous` or `unsupported` | 2 | No probe or cache entry. Use `market-map` to inspect alternatives. |
| `unavailable` | 2 | Never stored. Check the installation with `scraperx doctor` and retry later if the service is unavailable. |

### 7. OSINT scraping primitives (1.7.0+)

Six reusable building-blocks ported from the s31/s32 wojak-wojtek session. Each one
replaces a recurring inline workaround with a typed, tested helper.

```python
from scraperx import (
    dismiss_cookie_banner,            # cookie_banner.py — 16 vendor selectors, fan-out probe
    extract_chart_data,               # js_state.py — pull Highcharts series WITHOUT OCR
    extract_spa_state,                # js_state.py — Next/Apollo/Redux hydration grab
    wayback_multi_generation_probe,   # wayback.py — multi-URL-family CDX recovery
    parse_pdf_with_columns,           # pdf_text_parser.py — column-band tokeniser
    reverse_image_search,             # reverse_image.py — 6-engine fan-out (Yandex/Lens/...)
    QuotaSession,                     # quota_session.py — requests-cache + pyrate-limiter
)
```

**Cookie banner — auto-dismiss before scraping:**

```python
from playwright.sync_api import sync_playwright
from scraperx import dismiss_cookie_banner

with sync_playwright() as pw:
    browser = pw.chromium.launch(headless=True)
    page = browser.new_page()
    page.goto("https://www.yardeni.com/")
    r = dismiss_cookie_banner(page)
    print(r.vendor, r.matched_selector)  # "OneTrust", "#onetrust-accept-btn-handler"
```

**Highcharts data extraction — bypass OCR:**

```python
from scraperx import extract_chart_data
charts = extract_chart_data(page)         # one ChartSnapshot per Highcharts instance
for c in charts:
    print(c.title, [(s.name, len(s.data)) for s in c.series])
```

**Wayback date ranges and duplicate captures**

```python
from scraperx.wayback import query_cdx

captures = query_cdx(
    "example.org/", match_type="exact",
    from_ts="20240201", to_ts="202402", collapse="timestamp:8",
)
```

This selects February 2024 through the last second of February 29 and groups adjacent captures by day. Timestamp bounds accept 4, 6, 8, 10, 12 or 14 digits. A timestamp takes precedence over the year on its side of the range.

**Wayback multi-generation recovery — never declare a year unrecoverable
until you've tried every URL family:**

```python
from scraperx import wayback_multi_generation_probe
result = wayback_multi_generation_probe(
    domain="ici.org",
    url_family_generations=[
        "ici.org/info/",
        "ici.org/doc-server/info%3A",
        "ici.org/system/files/",
    ],
    year=2018,
)
print(result.matched_family, len(result.entries))
print(result.per_family_counts)  # honest "we tried everything" report
```

**Multi-column PDF parsing — chartbooks, factsheets:**

```python
from scraperx import parse_pdf_with_columns
result = parse_pdf_with_columns(
    path="/tmp/yardeni_sp546fundamentals.pdf",
    section_re=r"Sector Earnings Revisions",
    footer_re=r"Source: Yardeni",
    sector_aliases={"Info Tech": "Information Technology"},
)
for r in result.rows:
    print(r.label, r.values)
```

**Reverse-image fan-out — different corpora hit different sources:**

```python
from scraperx import reverse_image_search
hits = reverse_image_search("https://example.com/avatar.jpg", fetch=False)
for h in hits:
    print(f"{h.engine:10s}  {h.search_url}")
```

**Cached + rate-limited HTTP session with auth-header hygiene:**

```python
from pyrate_limiter import Rate, Duration
from scraperx import QuotaSession
sess = QuotaSession(
    cache_path="~/.scraperx/finnhub-cache.sqlite",
    rates=[Rate(60, Duration.SECOND), Rate(50_000, Duration.DAY)],
    auth_headers=("X-Finnhub-Token", "Authorization"),
    bucket_name="finnhub-free",
)
resp = sess.get("https://finnhub.io/api/v1/stock/profile2", params={"symbol": "AAPL"})
```

Auth headers are excluded from the cache key (no token-leakage in the SQLite file)
— see the QuotaSession docstring for the cache-collision trade-off.

---

## Demo

What a session looks like.

### Scrape a tweet with full 1.3.0 context

```text
$ scraperx https://x.com/user/status/1234567890 --json
{
  "id": "1234567890",
  "author_handle": "user",
  "text": "Thread 🧵 on why on-chain auth matters...",
  "is_reply": false,
  "is_quote": false,
  "conversation_id": "1234567890",
  "created_at": "Thu Apr 17 09:12:00 +0000 2026",
  "author_verified": true,
  "author_verified_type": "business",
  "author_followers": 42000,
  "author_joined": "Wed Jan 03 12:00:00 +0000 2018",
  ...
}
```

### Reconstruct a thread and verify it

```text
$ scraperx https://x.com/user/status/1234567890 --thread
Thread (5 tweets by @user)
  [1/5] Thread 🧵 on why on-chain auth matters...
  [2/5] First: identity claims live in the address, not the handle.
  [3/5] Second: handles are mutable. Numeric IDs are not.
  [4/5] Third: this is what ThreadAuthenticity actually checks.
  [5/5] Source code: https://github.com/prezis/scraperx

Authenticity: OK
  ✓ same_conversation (all share conversation_id=1234567890)
  ✓ single_author    (all by author_id=987654321)
  ✓ chronological    (timestamps non-decreasing)
  ✓ no_interpolation (every reply resolves to a parent in the thread)
```

### Find embedded videos on a random webpage

```text
$ scraperx discover https://some-company.example.com/product-tour
Found 2 video(s):
  youtube  id=dQw4w9WgXcQ  https://www.youtube.com/watch?v=dQw4w9WgXcQ
  vimeo    id=76979871     https://vimeo.com/76979871
```

### Transcribe a Vimeo video (auto-captions or whisper)

```text
$ scraperx https://vimeo.com/76979871
Title: Sintel — The Durian Open Movie Project
Author: Blender Foundation
Duration: 888s
Method:   text_tracks   (creator-uploaded VTT used)

Transcript:
SINTEL: Wait! Hey wait... Please don't go...
...
```

---

## Comparison with alternatives

scraperx sits in a different niche than high-volume scrapers like `snscrape` or `yt-dlp`. It focuses on **per-URL enrichment** — authenticity signals, impersonation checks, and cross-provider video discovery — with a stdlib-only core and no API keys. Use the table below to pick the right tool for your job.

| Feature | scraperx | snscrape | tweepy | yt-dlp | twikit |
|---|:---:|:---:|:---:|:---:|:---:|
| Requires API keys | ❌ | ❌ | ✅ | ❌ | ❌ |
| Requires account credentials | ❌ | ❌ | ✅ | ❌ | ✅ |
| X/Twitter tweet scraping | ✅ | ⚠️ (broken post-API changes) | ✅ | ❌ | ✅ |
| X/Twitter thread reconstruction | ✅ | ❌ | ⚠️ (manual) | ❌ | ⚠️ (manual) |
| X/Twitter search | ✅ | ⚠️ | ✅ | ❌ | ✅ |
| X/Twitter profile | ✅ | ✅ | ✅ | ❌ | ✅ |
| YouTube transcription | ✅ | ❌ | ❌ | ⚠️ (subs only, no ASR) | ❌ |
| Vimeo transcription | ✅ | ❌ | ❌ | ⚠️ (subs if available) | ❌ |
| Generic video discovery (page → embeds) | ✅ | ❌ | ❌ | ⚠️ (direct URL only) | ❌ |
| Thread authenticity verification | ✅ | ❌ | ❌ | ❌ | ❌ |
| Impersonation detection (avatar pHash) | ✅ | ❌ | ❌ | ❌ | ❌ |
| Scam content detection | ✅ | ❌ | ❌ | ❌ | ❌ |
| Python 3.10+ | ✅ | ✅ (3.8+) | ✅ | ✅ | ✅ |
| Active maintenance (2025-2026) | ✅ | ❌ (last commit 2023-11) | ✅ | ✅ | ✅ |
| Stars (Apr 2026) | 1 | 5.3k | 11.1k | 157k | 4.3k |
| License | MIT | GPL-3.0 | MIT | Unlicense | MIT |

**When to choose what:**
- **scraperx** — verify a specific URL or thread (authenticity, impersonation, embed discovery). Unique: perceptual-hash impersonation + thread authenticity scoring + cross-provider video discovery in one import.
- **snscrape** — historical archives. Note: effectively unmaintained since Nov 2023; Twitter support broke post-API changes.
- **tweepy** — when you already have official X API keys and need the full documented endpoint surface.
- **yt-dlp** — high-volume video downloading. Reference tool; scraperx uses it internally for audio extraction.
- **twikit** — logged-in X scraping (DMs, posting). scraperx deliberately avoids account-bound endpoints.

**Honest caveats:** scraperx is new and small (low single-digit stars as of April 2026) compared to `yt-dlp` (157k) or `tweepy` (11k). For Instagram, use `instaloader`. For high-volume X scraping with an account, use `twikit` or `twscrape`. scraperx isn't a replacement for those — it's the glue layer for authenticity + discovery on top of them.

---

## Pump.fun profiles, rankings and callouts

Use a public nickname or a full Solana wallet address. King of the Pump is a
third-party index. It receives the search term and the public names or addresses
needed for cross-checks. These commands need no login, API key or AI service.
Never pass a seed phrase, private key or confidential watchlist.

### Find a profile

```bash
scraperx pumpfun --exact Example
scraperx pumpfun --exact "$PUBLIC_WALLET"
scraperx pumpfun --exact Example --expect "$PUBLIC_WALLET"
scraperx pumpfun Exam --csv
```

`Example` is fictional. Set `PUBLIC_WALLET` to a public address before using the
address examples. The first command looks up a nickname. The second reverses
the lookup. The third compares the result with a known address locally.
The last command includes similar names as separate candidates.

To attribute a **query** to a profile, require all three checks.

- `exact_match` is true. ASCII nickname matching ignores case. Addresses are case-sensitive.
- `status` is `consistent`. The nickname, wallet and user ID agree in both directions.
- `wallet` contains a full address. Keep `candidate_wallet` separate.

A consistent result for a similar name belongs to that name only. A match
records the index's claim at `checked_utc`. It cannot prove who controls a key.
A `mismatch` means the returned wallet differs from `--expect`.
Treat ambiguous, conflicting or missing results as unresolved.

### Compare callers

```bash
scraperx pumpfun --top 5 --window daily
scraperx pumpfun --top 10 --window weekly --csv
scraperx pumpfun --top 10 --window monthly
```

Use 1–10 search terms or 1–10 ranked profiles per invocation. The default
period for rankings is weekly. The CLI prints JSON by default. Exit code 0
means all returned rows are consistent, 1 means some rows need review, and
2 indicates invalid arguments or a failed ranking request. Inspect each row,
including `exact_match`, even on success.

| Field | Interpretation |
|---|---|
| `window`, `builtAt` | Ranking period and the publisher's build timestamp |
| `calls`, `twoX`, `med` | Call count, percentage reaching at least 2× and median multiplier |
| `tailers`, `tailCalls` | Buyer and call counts as reported by the index |
| `tailPnl1h`, `tailPnl4h`, `tailPnl24h` | Reported buyer PnL for each horizon. Missing values stay null in JSON |

Buyer PnL measures a different population from the caller's own trades.
A call reaching 2× does not imply that a buyer sold at that price.
ScraperX does not reconstruct trade history or execute orders.

### Inspect a sample of posts

```bash
scraperx pump-posts
```

The Board supplies a limited snapshot. `observed_ms` dates the snapshot and
`called_ms` dates each indexed callout, both in Unix milliseconds. The reader
checks the source link, call ID, mint and freshness. A missing post can fall
outside the sample. The feed has no stable author ID, so a nickname alone
cannot link a post to a wallet.

### Check the displayed table

```bash
# Parse a rendered table saved locally. This step works offline.
python -m pip install scrapling
scraperx pump-board --html board.html

# Optional live read in a fresh browser context.
python -m pip install "playwright>=1.58"
python -m playwright install chromium
scraperx pump-board --render monthly
```

The rendered table and ranking JSON share a publisher. Comparing them checks
transcription. The displayed percentages are rounded and abbreviated counts
stay under `display`. The buyer PnL cell may show a 4-hour fallback in the
24-hour column, so the parser labels it `buyerPnlUnknownHorizon`.
Use the JSON ranking when the exact horizon matters. Respect access denials
and rate limits. Keep saved pages and exports outside version control.

## CLI reference

```
scraperx [URL|@handle] [OPTIONS]
scraperx pumpfun [--exact] NAME_OR_ADDRESS... [--expect ADDRESS] [--csv]
scraperx pumpfun --top N [--window daily|weekly|monthly] [--csv]
scraperx pump-posts
scraperx pump-board (--html FILE | --render daily|weekly|monthly)

Positional:
  URL|@handle         Tweet URL, profile URL, YouTube/Vimeo URL, or @handle

Options:
  --json              JSON output
  --thread            Fetch full thread (for tweet URLs)
  --cookies PATH      Cookies file for yt-dlp
  --whisper-model M   Whisper model: base | medium | large (default: base)
  --language CODE     YouTube language (default auto, e.g. pl or en)
  --force-whisper     Skip auto-captions, go straight to Whisper
  -v, --verbose       Debug logging

Subcommands:

  scraperx search QUERY [OPTIONS]
    -n, --limit N         Max results (default: 10)
    -t, --time {d,w,m,y}  Day / week / month / year
    --backend {auto,desearch,brave,ddg}
                          auto (default) = Desearch when SCRAPERX_DESEARCH_API_KEY is set,
                          then Brave when SCRAPERX_BRAVE_API_KEY is set, then DuckDuckGo;
                          desearch / brave / ddg = only that one
    --json
    --fast                Tweet IDs only (skip FxTwitter enrichment)

  scraperx discover URL
    List embedded videos found on a webpage (6 providers).

  scraperx doctor [--json]
    System diagnostic — check Python, GPU, Ollama, optional deps,
    system tools (yt-dlp, ffmpeg). Prints install hints for missing extras.
```

**Example — check what optional features you have ready:**

```bash
$ scraperx doctor
scraperx doctor — system diagnostic

Python:   3.12.3
Platform: Linux x86_64

GPU acceleration:
  ✓ NVIDIA CUDA: NVIDIA GeForce RTX 5090, 32607 MiB, 570.211.01

Optional libraries:
  ✓ PIL
  ✓ faster_whisper (1.2.1)
  ✓ bs4
  ✗ imagehash        — pip install 'prezis-scraperx[vision] @ git+https://github.com/prezis/scraperx.git@main'      # perceptual avatar hashing

Summary:
  ✓ Fast transcription ready (faster-whisper + GPU)
  ! Avatar matching falls back to SHA256 — install: pip install 'prezis-scraperx[vision] @ git+https://github.com/prezis/scraperx.git@main'
  ...
```

---

## Testing

```bash
pytest -v
# proven offline: a fresh network namespace with only loopback up (the crawl tests serve pages on 127.0.0.1)
unshare -rn sh -c 'ip link set lo up && exec python -m pytest -q'
```

All tests are mocked — no external network, no subprocess, no filesystem side effects. Runs in ~3 seconds. CI runs on
Python 3.10, 3.11, 3.12. Without DNS, `tests/conftest.py` gives the stand-in hosts (`example.com`, …) a public address so
smart_fetch's SSRF guard does not refuse them; nothing connects to it. 2026-10-28 offline: 1025 passed, 1 skipped.
Opt-in live smoke tests: `SCRAPERX_LIVE=1`.

---

## Data storage

`~/.scraperx/social.db` (SQLite):

| Table | TTL | Purpose |
|---|---|---|
| `tweets` | forever | scraped tweet content + metadata |
| `profiles` | 7 days | re-scraped when stale |
| `token_mentions` | forever | `$CASHTAG` + token matches |
| `search_cache` | 1 hour | cached search results |
| `avatar_hash` | 30 days | perceptual hashes for AvatarMatcher |
| `verified_avatars` | forever | rolling-window known-good hashes |

---

## Dependencies

**Required:** Python 3.10+. Stdlib only — no pip installs for core tweet/profile/thread/search scraping.

**Optional (install via extras):**
- `faster-whisper>=1.2.1` (`[whisper]`) — GPU-accelerated transcription
- `imagehash>=4.3` + `Pillow>=10.0` (`[vision]`) — perceptual avatar matching
- `beautifulsoup4>=4.14.3` (`[video-discovery]`) — more robust video discovery
- `twscrape>=0.17.0` (`[twscrape]`) — optional account-backed X scraping

**Optional system tools:**
- `yt-dlp` — audio download for Vimeo/YouTube whisper path, tweet video fetch
- `whisper` CLI — fallback when `faster-whisper` unavailable

---

## Contributing

Issues and PRs welcome. See [CONTRIBUTING.md](CONTRIBUTING.md) for dev setup + testing.

## Changelog

See [CHANGELOG.md](CHANGELOG.md). Current source version **1.14.0**.

## Security

Reports of security issues: see [SECURITY.md](SECURITY.md).

## License

[MIT](LICENSE) — do what you want, attribution appreciated.

## Acknowledgments

Stands on the shoulders of:
- [FxTwitter](https://github.com/FixTweet/FxTwitter) and [vxTwitter](https://github.com/dylanpdx/BetterTwitFix) — the oauth-free tweet APIs that make this possible
- [yt-dlp](https://github.com/yt-dlp/yt-dlp) — 1800+ video-site extractors
- [faster-whisper](https://github.com/SYSTRAN/faster-whisper) — 4× speedup over OpenAI Whisper
- [imagehash](https://github.com/JohannesBuchner/imagehash) — perceptual hashing

## Telegram public channels (no account)

`scraperx.telegram` reads the web preview every public channel has at `https://t.me/s/<channel>`: plain HTTP, no
account, API id or phone number (the route used by open-source scrapers such as axmaier/tme-s). 20 messages per page,
paged back with `?before=<id>`; the preview's own `?q=` search works inside one channel.

```python
from scraperx import get_telegram_posts, search_telegram_channel, get_telegram_channel

posts = get_telegram_posts("durov", limit=45)          # newest first: id, url, text, date, views, author,
                                                       # forwarded / forwarded_from, photos, videos, links, reactions
hits = search_telegram_channel("telegram", "stories")
info = get_telegram_channel("durov")                   # title, description, verified, subscribers
```

```bash
scraperx telegram posts durov -n 45 [--before 531] [--json]
scraperx telegram search telegram stories
scraperx telegram info durov
```

`views` / `subscribers` are Telegram's rounded display values as ints ("1.61M" → 1610000; the text stays in
`views_text`). Media URLs are Telegram CDN links with short-lived tokens. Live 2026-10-28: 45 messages of @durov over
3 pages in under a second each. A private channel, a user or a bot has no preview: `TelegramError`.

## Bluesky (no account)

`scraperx.bluesky` reads Bluesky's public AppView over plain HTTPS: post search, an account's posts (reposts marked with
`reposted_by`), a thread flattened depth-first, a profile. Search answers without login only on `api.bsky.app` and only
its first page (the cursor page is refused, 403), so one search returns at most 100 posts; the rest has no such limit.

```bash
scraperx bluesky search solana wallet -n 25 [--sort latest|top]
scraperx bluesky user bsky.app -n 50 [--no-reposts] [--replies]
scraperx bluesky thread https://bsky.app/profile/<handle>/post/<rkey>
scraperx bluesky profile bsky.app
```

## Reddit scraping + self-learning method telemetry

### `scraperx.reddit` — tiered NO-LOGIN Reddit scraper

Search, listings, and full threads (flattened comment trees) with no OAuth,
no account, no API key. Three tiers, cheapest → most resilient:

1. **TIER 1 `old_json`** — `old.reddit.com/....json` (structured; browser UA
   required; one jittered retry on transient 403/429 bursts)
2. **TIER 2 `redlib`** — public redlib/libreddit mirror pool, round-robin, HTML-parsed
   from redlib's post and comment blocks: exact score, author, created time, flair,
   body, comment count, stickied; comments with author, score, depth and parent
   (`upvote_ratio` is not shown by redlib and stays 0.0)
3. **TIER 3 `stealth` / `stealth_mirror`** — scrapling stealth Chromium (headless)
   against the `.json` URL, then against the mirrors (beats JS-challenge
   walls AND reddit.com IP-blocks — mirrors proxy Reddit from their own IPs)

When this host is blocked by Reddit (the case here since 2026-07), the working path is
`stealth_mirror`: 251 successful calls 2026-07-29 → 2026-09-24, and on 2026-10-28 all five
default mirrors served pages through it (9-14 s per page, ~1.1 GB peak RSS for the browser).
A mirror whose own Reddit fetch fails answers 404 and the next one is tried (safereddit.com did
that on thread pages while serving listings and search). A mirror page counts as served only when it
is a redlib page (`#column_one`): a 200 carrying redlib's error page, an Anubis / Cloudflare page or
anything else moves on to the next mirror. Each mirror's outcome is recorded in the method-telemetry ledger (separately for plain HTTP and the stealth browser), so a new process tries the mirrors that have been working first instead of always starting on the same one. old.reddit.com's `.json` now redirects logged-out clients
to its login page (2026-10-28); that is reported by name.

Where a mirror page's time goes (measured 2026-10-28 on redlib.r4fo.com, browser Navigation Timing):
the mirror's server answers in 1.1-2.0 s, the HTML downloads in ~0.05 s, and the rest is the browser
waiting for the page to settle plus a fixed 2 s pause. Removed: the fixed 2 s (`wait_ms=0`; content
complete on 12 of 12 pages without it). Measured and NOT worth building: ad blocking (a redlib page
makes 22 requests, all to the mirror itself, none third-party), one browser for many pages (browser
start is 0.4-0.6 s), and waiting for `#column_one` instead of network idle (parallel A/B over 8
pages: 207.6 s vs 170.5 s, not faster). The remaining spread (9 s to 40 s per page through the
evening) is the mirror's own load.

```python
from scraperx.reddit import RedditScraper, search_reddit, search_subreddit, get_thread, get_subreddit_posts

posts = search_reddit("solana wallet drained", sort="new", time_filter="week")  # all of Reddit
posts = search_subreddit("ethereum", "alchemy", limit=10, sort="new")
thread = get_thread("https://www.reddit.com/r/ethereum/comments/abc123/x/")
hot = get_subreddit_posts("ethereum", sort="hot", limit=25)
# package-level: scraperx.get_reddit_thread (scraperx.get_thread is the X/Twitter one)
```

```bash
scraperx reddit search solana wallet drained --sort new -n 10        # all of Reddit
scraperx reddit search alchemy --sub ethereum                          # one subreddit
scraperx reddit sub solana --sort new
scraperx reddit thread https://www.reddit.com/r/solana/comments/<id>/<slug>/ [--json]
# stderr names the source, e.g. "source: stealth_mirror via https://redlib.r4fo.com"
scraperx reddit comments '"wallet drained"' --sub ledgerwallet -n 60   # search COMMENTS (Arctic Shift archive)
scraperx reddit user some_author -n 50                                 # an author's posts + comments (archive)
```

Comment search and author history come from the Arctic Shift archive (`scraperx.reddit_archive`, plain HTTP, no
browser): full-text needs a subreddit or an author, very active subreddits can time out server-side (422, retried
once), and an archived item's `score` is from archive time (0/1 until it is re-read ~36 h after posting). Every post
and comment carries `score_as_of` (when its numbers were read) so live and archived scores are never mixed blindly.
Live 2026-10-28: "drained" in r/ledgerwallet comments → 60 hits over 14 days in 5 s; a user's 20 posts + 20 comments
in 2 s. Mirror listings page past 25 posts through redlib's NEXT link (50 posts of r/solana/new in 51 s).

Politeness is built in (~1-2 req/s with jitter; mirrors are rotated so the load spreads
over the volunteer instances, and a failed mirror waits 10 min at the back). Every result
carries `.tier` so you know which method produced it; `scraper.last_tier_used` tells you
what worked last and `scraper.last_mirror_used` which mirror served it. Mirror pages hold
25 posts, so a larger `limit` returns at most 25 from the mirror tiers.

### `scraperx.method_telemetry` — scrapers that LEARN which method works

Instead of a hardcoded tier order forever, every tier attempt is recorded to
`~/.scraperx/method-telemetry.jsonl` (same JSONL convention as the GitHub
analyzer's `verdicts.jsonl`), and each call re-ranks methods by **recent
success-rate** — exponentially time-decayed (6 h half-life) over a last-200
sliding window:

- **< 5 samples** for a method → neutral prior (0.5) → caller's default order
- a **proven** method (→1.0) rises above untried ones; a **failing** one
  (→0.0) sinks below them; decay means a transient block heals itself
- stdlib-only, **fail-open**: any telemetry error degrades to the default
  order and never breaks a scrape

```python
from scraperx.method_telemetry import record, preferred_order, method_stats

record("reddit", "old_json", "old.reddit.com", False, latency_ms=412.7, http_status=403)
preferred_order("reddit", ("old_json", "redlib", "stealth", "stealth_mirror"))
# → ["redlib", "stealth", "stealth_mirror", "old_json"] once old_json keeps failing
method_stats("reddit")   # raw per-method {n, successes, success_rate, avg_latency_ms}
```

`RedditScraper` wires this in by default (`adaptive_tiers=True`): a blocked
`old.reddit.com` demotes TIER 1 below the mirrors on subsequent calls, and
recovers automatically once it works again. Opt out per-instance with
`RedditScraper(adaptive_tiers=False)`; point the ledger elsewhere (tests/CI)
with `SCRAPERX_METHOD_TELEMETRY_PATH=/path/to/ledger.jsonl`. Any tiered
scraper can adopt the same two calls — the ledger is namespaced by `scraper`.

## Persistent stealth sessions — carrying cookies across calls (1.9.0+)

By default every stealth fetch starts from a **cold, temporary browser profile**: it
re-solves Turnstile (30-90 s), and it cannot present a cookie you obtained earlier.
Give it a profile directory and both problems go away.

```python
from scraperx import smart_fetch

PROFILE = "~/.cache/scraperx/profiles/example.com"   # one dir PER HOST

r1 = smart_fetch("https://example.com/a", prefer="scrapling_stealth",
                 stealth_profile=PROFILE)           # solves the challenge
r2 = smart_fetch("https://example.com/b", prefer="scrapling_stealth",
                 stealth_profile=PROFILE)           # reuses the clearance
```

The directory is created if absent and `~` is expanded. Clearance cookies — and any
login established in that profile — persist across calls **and across process
restarts**, because Scrapling launches a persistent browser context instead of a
throwaway one.

Everything else upstream exposes is reachable through `stealth_kwargs`:

```python
smart_fetch(url, prefer="scrapling_stealth",
            stealth_profile=PROFILE,
            stealth_kwargs={"proxy": "socks5://127.0.0.1:1080",
                            "locale": "pl-PL", "timezone_id": "Europe/Warsaw"})
```

Authoritative key list: `scrapling.engines._browsers._types`. `stealth_kwargs` is
merged **after** `stealth_profile`, so an explicit `user_data_dir` wins.

⚠ **`proxy_rotator` and persistence are mutually exclusive** — upstream takes a
different, non-persistent branch when a rotator is set. Pick one.

⚠ **A cookie is necessary, not sufficient.** Persistence beats the *challenge* layer.
It does not beat behavioural detection or an account ban — for that,
`fingerprint_audit.diagnose_403()` returns `behavior-or-account`, and that verdict is
**terminal**: a fresh token or fingerprint will not help.

### N URLs on ONE browser (1.10.0+)

`stealth_profile=` makes the *cookie* persist. It does not stop each call building and
tearing down a whole Chromium. For a batch, hold the session open:

```python
from scraperx import stealth_session, fetch_stealth_session

# You drive the loop — early exit, tier ladders, interleaved logic:
with stealth_session(profile="~/.cache/scraperx/profiles/example.com") as s:
    for url in urls:
        content, status = s.fetch(url)

# Or you just have a list:
for r in fetch_stealth_session(urls, profile="~/.cache/scraperx/profiles/example.com"):
    if r.ok:
        save(r.url, r.content)
    else:
        log.warning("%s -> %s (%s)", r.url, r.error, r.error_kind)
```

`StealthPageResult` carries `url / index / content / http_status / error / error_kind /
elapsed_ms`, with `.ok` using the same empty-body-only test as the cascade.

**Failure semantics**, because a batch fails differently from a single fetch:

| what happened | what you get |
|---|---|
| site/transport failure on URL 7 of 20 | that result gets `error_kind="fetch"`; URL 8 continues on the same warm session |
| **a code defect** (`TypeError` etc.) | **re-raises and aborts** — a wall never aborts, so you can always tell them apart |
| `max_total_seconds` exceeded | remaining URLs yielded as `error_kind="skipped"`, never silently dropped |
| browser page pool wedges | session restarts itself once per URL, bounded at 2 per batch |

⚠ **If you `break` out of `fetch_stealth_session`, close the generator** —
`contextlib.closing(...)` or `gen.close()` — or use `stealth_session()` directly.
CPython refcounting usually finalises it for you, but a leaked generator is a leaked
headless browser.

⚠ **`max_pages` > 1 raises `ValueError` on purpose.** It is a lying knob upstream:
`StealthySession(max_pages=5).max_pages` is `1` while its config says `5`. Fetches are
serial regardless — `fetch()` blocks. Rejected loudly rather than accepted and ignored.

**Measured** (2026-08-02, live, `example.com` ×3 per arm — unwalled on purpose, so the
number isolates browser-start amortization):

| | one-shot ×3 | ONE session ×3 |
|---|---|---|
| total | 2.6 s | **1.3 s** |
| browser start | paid 3× | 0.3 s, once |
| per fetch | 957 / 799 / 818 ms | 408 / 246 / **233 ms** |

Session wins ~50%; the marginal fetch is ~3.5× cheaper, and the win grows with N.

⚠ **After upgrading `scrapling`, re-install the browser** — the pin moves:

```bash
python3 -m patchright install chromium    # no root, ~114 MB into ~/.cache
```

Skipping it kills EVERY stealth call (`Executable doesn't exist at
…/chromium-<N>/chrome-linux64/chrome`) — including `fetch_stealth`, not just sessions.
A mocked test suite cannot see a missing binary: 891 offline tests were green here while
the feature was completely dead. Always follow an upgrade with one live fetch.

## Documentation crawling + fingerprint self-audit

Both modules shipped in the 1.7.0→1.8.0 window and were absent from this README
until 2026-08-02. Documented here so the front page matches what installs.

### `scraperx.docs_crawler` — "I read every page", made verifiable

Born from a 2026-05-03 incident: an agent claimed it had read a vendor's API docs
after reading 5 of 82 pages. This crawler makes coverage checkable instead of
asserted.

```bash
scraperx docs-crawl https://docs.example.com/
# → ./docs-crawl-docs.example.com/_DIGEST.md  ← per-page byte/word counts
# → ./docs-crawl-docs.example.com/*.txt       ← extracted prose, ready to grep
# → ./docs-crawl-docs.example.com/_SHELLS.md  ← pages <500 chars, need a real render
```

Discovers URLs via `sitemap.xml` (with a namespace-agnostic fallback for
non-conformant XML) or an explicit list; fetches with a browser UA; extracts prose
with a *deliberately less aggressive* parser that keeps Docusaurus / VitePress /
mkdocs-material content — stripping `<nav>`/`<header>`/`<footer>` alongside
`<script>` was an earlier mistake that nuked 95% of the prose on Docusaurus sites.
Hardened against curl flag-injection (URLs starting with `-`, embedded line breaks,
non-http schemes) and path traversal on write.

Flags: `--max-pages`, `--user-agent`, `--timeout`, `--sleep-between`,
`--include-encoded-dups`. 22 tests in `tests/test_docs_crawler.py`.

### `scraperx.fingerprint_audit` — the self-check Scrapling does not have

Answers the question every blocked scrape needs answered before anyone touches
code: **what kind of 403 is this?**

```python
from scraperx.fingerprint_audit import diagnose_403

verdict = diagnose_403(url, proxy=..., headers=..., cookies=...)
verdict.likely_cause  # "fingerprint" | "ip" | "behavior-or-account" | "not-403"
```

It accepts `cookies=` and `proxy=`, so an **authenticated** request can be
diagnosed, not just an anonymous one. The `behavior-or-account` verdict is
**terminal by design** — it means a fresh token or a new fingerprint will not
help, so the correct next action is to stop, not to escalate. Treating it as
"try harder" burns days.

Use it before concluding that a site is walled. A surprising share of "walled"
verdicts are a local defect: on 2026-08-02 a consumer's stealth call had never
executed once (missing required argument, swallowed `TypeError`) while logging a
line indistinguishable from a Cloudflare block.

## Scrapling in scraperx (1.12.0+)

[Scrapling](https://github.com/D4Vinci/Scrapling) is the engine under the hard-web legs. What scraperx exposes of it, and
what it deliberately does not, is a generated table: [docs/SCRAPLING.md](docs/SCRAPLING.md) (`python -m scraperx.scrapling_caps`).

```python
from scraperx import crawl, fetch_markdown, adaptive_parse

out = crawl("https://example.com", fields={"title": "h1::text", "links[]": "a::attr(href)"}, max_pages=20)
out.items, out.stats, out.refused           # refused = links the SSRF guard blocked

md = fetch_markdown("https://example.com/post", stealth=False)   # sanitised: hidden text and scripts removed

page = adaptive_parse(html, url="https://shop.example/list")     # selectors that survive a redesign
page.css(".price", auto_save=True)           # learn once ...
page.css(".price", adaptive=True)            # ... relocate after the markup changes
```

Install: `pip install 'prezis-scraperx[crawl] @ git+https://github.com/prezis/scraperx.git@main'` (spiders), replace `[crawl]` with `[markdown]` or `[stealth]` (browser) and `scrapling install`
for the Chromium. After any Scrapling upgrade: `pytest` and `python tests/live/scrapling_live_probe.py`.
