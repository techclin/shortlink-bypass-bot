# © TECHCLIN Shortlink Bypass Bot

Telegram bot that takes a shortlink and returns the final link.
Send one link, or up to 5 links in one message.

Built on the MIT-licensed
[IndraYuda13/shortlink-bypass-bot](https://github.com/IndraYuda13/shortlink-bypass-bot)
engine, with a new TECHCLIN bot layer on top. See Attribution below.

## What is better here

- English, © TECHCLIN branding. No hardcoded group.
- Optional join gate for **your** group. Off by default.
- Multi-user queue. One slow link does not block everyone.
- Queue position, live progress, Cancel button.
- Up to 5 links per message, pulled out of normal text.
- Per-user cache and de-dupe. Final links are never shared across users,
  because they can be one-time verify/reward tokens.
- Open Link and Copy buttons on the result.
- `/history` and `/stats`, saved in sqlite. Restarts do not reprocess
  old Telegram updates.
- Rate limits: per-user job cap, global queue cap, cooldown, job timeout.
- Only supported public hosts reach the engine. Private/loopback and
  unsupported hosts are rejected first.
- Errors and captcha sitekeys are logged on the server, never shown to users.
- One-command VPS installer with systemd.

Cancel is cooperative: the result is suppressed and your slot frees at
once, but an engine thread already running may finish in the background.
Its result is discarded.

## Supported sites — honest status

Times are the upstream registry's typical times, not a promise.
"Extra service" means it will **not** work on a fresh install alone.

| Site | Status | Typical time | Extra service needed |
| --- | --- | --- | --- |
| aii.sh | Live bypass | ±52s | — |
| oii.la | Token bypass | ±1.8s | — |
| tpi.li | Token bypass | ±1.8s | — |
| ez4short.com | Live bypass | ±3.9s | — |
| link.adlink.click | Live bypass | ±5.5s | Chromium for fallback lane |
| sfl.gl | Live bypass | ±13.1s | WARP proxy fallback |
| shrinkme.click | Live bypass | ±13.3s | — |
| lnbz.la | Live bypass | ±19.7s | — |
| cuty.io | Live bypass | ±54–76s | Local Turnstile solver |
| exe.io | Live bypass | ±61–72s | Local Turnstile solver |
| xut.io | Live bypass | ±97–109s | IconCaptcha solver + FlareSolverr + Chromium |
| gplinks.co | Live bypass | ±149–150s | Local Turnstile solver + Chromium |
| liteshort.com | Live bypass | ±20–35s | — (link.liteshort.com sometimes Cloudflare-challenges) |
| shortano.link | Not working yet | — | Accepted egress still needed |
| shortino.link | Not working yet | — | Accepted egress still needed |
| srnky.com | Not working yet | — | Site's blog step is dead (taboola redirect) |
| oii.io | Not working yet | — | Local hCaptcha solver |
| shrtslug.biz | Not working yet | — | Local Turnstile solver (step 2) |
| fc-lc.xyz | Not working yet | — | Browser/FlareSolverr session (Cloudflare) |
| shrinki.cc | Not working yet | — | Local Turnstile solver (captcha enforced; VPS landing OK) |
| icutlink.com | Not working yet | — | Browser lane for its custom number captcha |

Shortlink sites change their flows often. A site that worked last month
can break without any code change here.

### Live sample check, 2026-12-18

Upstream sample links, run from a fresh local install with no extra
services running:

| Site | Result | Time | Final host |
| --- | --- | --- | --- |
| aii.sh | ✅ final link | 1.3s | shrinkbixby.com |
| ez4short.com | ✅ final link | 27.1s | tesskibidixxx.com |
| link.adlink.click | ✅ final link | 3.1s | www.diudemy.com |
| oii.la | ❌ captcha/token flow still required | 2.2s | — |
| tpi.li | ❌ captcha/token flow still required | 1.8s | — |
| shrinkme.click | ❌ captcha flow not replayed | 1.7s | — |
| lnbz.la | ❌ request failed | 33.0s | — |
| sfl.gl | ❌ request failed (no WARP proxy) | 0.7s | — |
| cuty.io | ❌ failed (no Turnstile solver) | 10.8s | — |
| exe.io / gplinks.co / xut.io | Not tested — extra services missing | — | — |

Sample links also expire, so a fail can mean a dead sample, a changed
flow, or this server's IP being blocked. Fresh links from real users are
the real test.

### Fresh-link check, 2026-12-18

Fresh sample links sent by the owner, run through the engine:

| Site | Result | Time | Final host |
| --- | --- | --- | --- |
| aii.sh | ✅ final link (cloud_theme blog chain) | 52.7s | get-to.link |
| liteshort.com | ✅ final link (blog loop + /links/go) | 21.4s | get-to.link |
| srnky.com | ❌ blog step dead (taboola redirect, no safelink form) | 3.3s | — |
| oii.io | ❌ hCaptcha enforced, no solver configured | 2.1s | — |
| shrtslug.biz | ❌ step 1 passed, step 2 Turnstile needs solver | 5.0s | — |
| fc-lc.xyz | ❌ Cloudflare challenge / connection reset | 1.6s | — |
| shrinki.cc | ❌ Cloudflare challenge here, shrinkme lane unproven | 3.0s | — |
| icutlink.com | ❌ Cloudflare challenge / HTTPS reset here | 1.5s | — |

Not-working-yet sites are rejected by the bot with a clear message
instead of wasting queue time. Their handlers/blockers are in the
engine so they can be finished when a solver or browser lane proves
them.

### VPS-egress check, 2026-12-18

Same fresh links re-run through the engine on a throwaway Linode
(Ubuntu 24.04, London, deleted after the test). The installer was
also proven there with a dummy token: packages, venv, Chromium,
`.env` chmod 600, systemd unit. A real-token Telegram test is still
pending. Results:

| Site | Result from VPS egress | Time | Final host |
| --- | --- | --- | --- |
| fc-lc.xyz | ❌ still Cloudflare managed challenge | 0.7s | — |
| shrinki.cc | ❌ landing OK, Turnstile enforced, no solver | 1.2s | — |
| icutlink.com | ❌ landing OK, custom number captcha mapped | 1.8s | — |
| srnky.com | ❌ blog step still dead (taboola) | 2.2s | — |
| oii.io | ❌ hCaptcha enforced, no solver | 1.4s | — |
| shrtslug.biz | ❌ step 2 Turnstile, no solver | 2.3s | — |

So VPS egress fixed the Cloudflare/HTTPS-reset problem for shrinki.cc
and icutlink.com; what blocks them now is captcha solving, same as
the other partial families. fc-lc.xyz challenges even a VPS IP.

## Install on a VPS (Ubuntu / Debian)

```bash
git clone https://github.com/techclin/shortlink-bypass-bot.git
cd shortlink-bypass-bot
sudo bash install.sh
```

The installer:

- installs Python, venv, xvfb and Chromium
- asks for your BotFather token with hidden input
- optionally asks for your group gate and admin ID
- writes `.env` with `chmod 600`
- creates a systemd service and starts it
- prints status and the useful commands

Re-running `sudo bash install.sh` updates the code, keeps `.env` and
`state/`, and restarts the bot.

## Run manually

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # put your token in .env
set -a; source .env; set +a
python3 bot.py
```

Test one link without Telegram:

```bash
python3 engine.py https://link.adlink.click/SfRi --pretty
```

## Commands

| Command | What it does |
| --- | --- |
| `/start`, `/help` | How to use the bot |
| `/bypass URL` | Bypass a link. Or just send the link(s) |
| `/supported` | Supported sites, times, extra-service needs |
| `/history` | Your recent results |
| `/stats` | Your stats. Admins also see totals |
| `/status` | Bot status, queue, workers |
| `/ping` | Check the bot is alive |

## Configuration

All config is environment variables. See `.env.example`.

| Variable | Default | Meaning |
| --- | --- | --- |
| `TELEGRAM_BOT_TOKEN` | — (required) | Token from @BotFather |
| `SHORTLINK_REQUIRED_JOIN_CHAT_ID` | empty = gate off | Your group chat ID |
| `SHORTLINK_REQUIRED_JOIN_TITLE` | empty | Your group title |
| `SHORTLINK_REQUIRED_JOIN_LINK` | empty | Your group invite link |
| `SHORTLINK_ADMIN_IDS` | empty | Comma-separated admin user IDs |
| `SHORTLINK_WORKERS` | `2` | Jobs running at the same time |
| `SHORTLINK_QUEUE_MAX` | `20` | Max queued + running jobs, all users |
| `SHORTLINK_PER_USER_MAX_JOBS` | `5` | Max jobs per user (1 running + queued) |
| `SHORTLINK_COOLDOWN_SECONDS` | `5` | Wait between submissions per user |
| `SHORTLINK_JOB_TIMEOUT_SECONDS` | `360` | Give up on a job after this |
| `SHORTLINK_CACHE_TTL_SECONDS` | `600` | Per-user result cache lifetime |
| `SHORTLINK_DB_PATH` | `state/bot.db` | sqlite file for history/stats/offset |

The join gate only turns on when chat ID, title **and** link are all set.
The bot must be an admin in the group to check membership.
`/start`, `/help`, `/supported`, `/status` and `/ping` work without joining.

## Extra services

These are **not** in this repo. The sites above that need them will fail
honestly until you run them:

| Service | Used by | Default address |
| --- | --- | --- |
| Turnstile solver API | cuty.io, exe.io, gplinks.co, shrtslug.biz, shrinki.cc | `http://127.0.0.1:5000` |
| hCaptcha solver API | oii.io | set `SHORTLINK_BYPASS_OII_HCAPTCHA_SOLVER_URL` |
| WARP proxy | sfl.gl fallback | `http://127.0.0.1:40000` |
| IconCaptcha solver | xut.io | `http://127.0.0.1:8091/solve` |
| FlareSolverr modules | xut.io | via `SHORTLINK_BYPASS_XUT_HELPER_PYTHONPATH` |

Override addresses with the `SHORTLINK_BYPASS_*` variables in `.env.example`.

## How it works

- `bot.py` — Telegram polling, queue/workers, gate, cache, sqlite store.
  Polling never waits on a job.
- `engine.py` — detects the site family and runs the right handler.
- `supported_sites.py` — registry: status, typical times, extra services.
- `*_http_fast.py` / `*_live_browser.py` — per-family lanes. Fast HTTP
  first, Chromium fallback where one exists.
- `install.sh` — VPS installer. `systemd/` has the unit example.

## Tests

```bash
.venv/bin/python -m unittest discover -s tests
```

## Roadmap

- Fresh-link retest of oii.la, tpi.li, shrinkme.click and lnbz.la, and
  fix the lanes that changed. (aii.sh token extraction is dead; the
  cloud_theme blog chain replaced it on 2026-12-18.)
- Solver run to finish shrtslug.biz and shrinki.cc (Turnstile) and
  oii.io (hCaptcha); browser lane for icutlink.com's number captcha
  and fc-lc.xyz's Cloudflare challenge (VPS egress alone did not
  pass it, 2026-12-18).
- Bundle or document a Turnstile solver setup for cuty/exe/gplinks.
- WARP proxy setup in the installer for sfl.gl.
- More shortlink families, added with live proof, not guesses.

## Attribution and license

MIT. Original engine and handlers © 2026 Indra Yuda,
[IndraYuda13/shortlink-bypass-bot](https://github.com/IndraYuda13/shortlink-bypass-bot).
The original copyright notice is kept in `LICENSE`, as MIT requires.
TECHCLIN bot layer, installer and docs are part of this repo under the
same license.

Use it on links you have a right to open. Shortlink sites may block
servers or change flows at any time; no bypass is guaranteed.
