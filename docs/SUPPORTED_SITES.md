# Supported Sites Registry

This document mirrors `supported_sites.py`, which is the canonical machine-readable registry for bot commands and future API integration.

## Status meanings

- `live_bypass`: current lane is considered working for the captured sample and returns the downstream final URL.
- `token_bypass`: handler returns the downstream target from a decoded token or embedded payload, but full live gate execution is not proven.
- `analysis_only`: handler maps useful facts but does not return a final target.
- `partial`: handler or mapped flow exists, but a current blocker prevents final success.
- `unsupported`: sample/oracle is known, but no handler exists yet.

## Current registry

| Host | Status | Command alias | Handler | Sample | Expected final | Current blocker / proof |
| --- | --- | --- | --- | --- | --- | --- |
| `link.adlink.click` | `live_bypass` | `adlink` | `_handle_adlink_click` | `https://link.adlink.click/SfRi` | `https://earn-pepe.com/…` | Live recheck on 2026-04-28 returned the final URL. |
| `shrinkme.click` | `live_bypass` | `shrinkme` | `_handle_shrinkme` | `https://shrinkme.click/ZTvkQYPJ` | `https://claimcoin.in/…` | Live recheck on 2026-04-28 returned the final URL. |
| `shortano.link` | `partial` | `shortano` | `_handle_shortano_family` | `https://shortano.link/sOxx` | pending | ClaimCoin `/links/go/72` redirected here; direct HTTP/curl_cffi hit Cloudflare, and corrected FlareSolverr session mode reaches `Proxy/VPN Detected` before timer/form mapping. |
| `shortino.link` | `partial` | `shortino` | `_handle_shortano_family` | pending live alias | pending | ClaimCoin wall exposes Shortino, but the exact external alias still needs a live probe; routed through the same partial handler and accepted-egress requirement until proven different. |
| `ez4short.com` | `live_bypass` | `ez4short` | `_handle_ez4short` | `https://ez4short.com/qSyPzeo` | `https://tesskibidixxx.com` | User live bot run returned the expected final URL. |
| `lnbz.la` | `live_bypass` | `lnbz` | `_handle_lnbz` | `https://lnbz.la/Hmvp6` | `https://cryptoearns.com/…` | Prior live run returned the expected final URL. |
| `oii.la` | `token_bypass` | `oii` | `_handle_token_landing` | `https://oii.la/BW8ntz` | `https://onlyfaucet.com/…` | Token extraction works, full Turnstile/timer lane not proven. |
| `tpi.li` | `token_bypass` | `tpi` | `_handle_token_landing` | `https://tpi.li/Dd5xka` | `https://99faucet.com/…` | Token extraction works, full Turnstile/timer lane not proven. |
| `aii.sh` | `live_bypass` | `aii` | `_handle_cloud_theme` | fresh sample 2026-12-18 | `https://get-to.link/…` | cloud_theme blog chain proven live 52.7s. Token extraction is dead. |
| `xut.io` | `live_bypass` | `xut` | `_handle_autodime_cwsafelink` | `https://xut.io/hd7AOJ` | `http://tesskibidixxx.com` | Live helper returned final after IconCaptcha Step 1, gamescrate Step 5, xut Step 6, and exact `Get Link` click. |
| `cuty.io` | `live_bypass` | `cuty` | `_handle_cuty` | `https://cuty.io/AfaX6jx` | `https://google.com` | HTTP fast helper now returns `https://www.google.com/` via Cuttlinks form replay + local Turnstile solver; VHit replay is opt-in and CDP browser remains fallback. |
| `gplinks.co` | `live_bypass` | `gplinks` | `_handle_gplinks` | `https://gplinks.co/YVTC` | `http://tesskibidixxx.com` | HTTP-core lane is default-on with Turnstile prewarm before browser fallback; latest proven final URL still came through the PowerGam browser lane and final Turnstile callback. |
| `sfl.gl` | `live_bypass` | `sfl` | `_handle_sfl` | `https://sfl.gl/18PZXXI9` | `https://google.com` | WARP proxy fallback reaches SafelinkU API flow and returns the expected final target. |
| `exe.io` | `live_bypass` | `exe` | `_handle_exe` | `https://exe.io/vkRI1` | `https://google.com` | Live engine recheck on 2026-04-28 returned the final URL after Turnstile solve and go-link submit. |
| `liteshort.com` | `live_bypass` | `liteshort` | `_handle_liteshort` | fresh sample 2026-12-18 | `https://get-to.link/…` | WP SafeLink blog loop proven live through the engine 21.4s; link.liteshort.com can intermittently Cloudflare-challenge. |
| `srnky.com` | `partial` | `srnky` | `_handle_cloud_theme` | fresh sample 2026-12-18 | pending | Blog step dead: taboola redirect, no safelink form. |
| `oii.io` | `partial` | `oiiio` | `_handle_oii_io` | fresh sample 2026-12-18 | pending | hCaptcha enforced; needs hCaptcha solver. Not oii.la. |
| `shrtslug.biz` | `partial` | `shrtslug` | `_handle_shrtslug` | fresh sample 2026-12-18 | pending | Step 1 free after adprobe; step 2 Turnstile needs solver. |
| `fc-lc.xyz` | `partial` | `fclc` | `_handle_fc_lc` | fresh sample 2026-12-18 | pending | Cloudflare managed challenge even from VPS egress + captcha behind it. |
| `shrinki.cc` | `partial` | `shrinki` | `_handle_shrinkme` | fresh sample 2026-12-18 | pending | ShrinkMe.io short domain; VPS landing OK, Turnstile enforced, solver hook wired. |
| `icutlink.com` | `partial` | `icutlink` | `_handle_icutlink` | fresh sample 2026-12-18 | pending | VPS landing OK; custom number-select captcha + tracking.eu.org/out.php chain mapped, needs browser lane. |

## Supported timing display

`/supported` and `/status` render the canonical speed-ranked list from `supported_sites.status_lines()`:

1. `oii.la / tpi.li` `±1.8s`
2. `ez4short.com` `±3.9s`
3. `link.adlink.click` `±5.5s`
4. `sfl.gl` `±13.1s`
5. `shrinkme.click` `±13.3s`
6. `lnbz.la` `±19.7s`
7. `liteshort.com` `±20-35s`
8. `aii.sh` `±52s`
9. `cuty.io` `±54-76s`
10. `exe.io` `±61-72s`
11. `xut.io` `±97-109s`
12. `gplinks.co` `±149-150s`

Each individual registry entry also exposes `method_summary`, `solve_time_label`, `solve_time_seconds_min`, and `solve_time_seconds_max` for API consumers. The grouped display list is exposed through `supported_sites.display_groups_as_dicts()`.

## Integration rule

Use `supported_sites.registry_as_dicts()` for per-host API-style JSON. Use `supported_sites.display_groups_as_dicts()` for the grouped speed-ranked API view. Use `supported_sites.status_lines()` for bot/status text. Avoid adding new hardcoded supported-site lists in `bot.py`, `README.md`, or future API handlers.
