# Changelog

## Unreleased (local)

- Throwaway Linode VPS test 2026-12-18 (Ubuntu 24.04, London,
  deleted after): installer proven end-to-end with a dummy token
  (packages, venv, Chromium snap, .env chmod 600, systemd enabled).
  Two bugs found and fixed: the bot stayed "active" retrying 401s on
  a wrong token and the traceback leaked the token URL into the
  journal. Now the token is validated at startup (getMe), all
  Telegram errors are sanitized, and install.sh requires the
  "Connected to Telegram" log line before claiming success (and
  stops the service on failure).
- VPS-egress engine retest of the fresh links: shrinki.cc landing
  reached (Turnstile enforced server-side; solver hook wired,
  still partial), icutlink.com landing reached and flow mapped
  (custom number-select captcha, partial, needs browser lane),
  fc-lc.xyz still Cloudflare-challenged even from a VPS IP,
  srnky/oii.io/shrtslug blockers unchanged.

- Fresh-link families probed live 2026-12-18:
  - aii.sh: token extraction is dead (final URL removed from the
    hidden token) and the old handler returned embedded-URL false
    positives. New cloud_theme blog-step handler proven live
    (52.7s, final host get-to.link). Embedded targets now require
    strong downstream markers.
  - liteshort.com: new WP SafeLink blog-loop + /links/go handler,
    proven live through the engine (21.4s, final host get-to.link).
    A UA/fingerprint mismatch caused Cloudflare challenges; the
    impersonated session no longer overrides User-Agent.
  - Registered honest not-working-yet families with named blockers
    and bot rejection: srnky.com (dead blog step), oii.io (hCaptcha
    solver), shrtslug.biz (Turnstile solver at step 2), fc-lc.xyz
    (Cloudflare), shrinki.cc (Cloudflare here, shrinkme lane),
    icutlink.com (HTTPS reset/Cloudflare here).

## TECHCLIN v1.0.0 (local, unreleased)

- New © TECHCLIN Telegram bot layer on the MIT-licensed
  IndraYuda13/shortlink-bypass-bot engine (upstream commit `12416bc`).
- English UI, optional join gate (off by default, no hardcoded group).
- Multi-user worker queue with position, cancel, per-user limits,
  cooldown, job timeout, and per-user cache/de-dupe.
- Up to 5 links per message; supported-host allowlist + SSRF guard.
- Progress/result messages with Open Link and Copy buttons.
- `/supported`, `/history`, `/stats` (admin totals), sqlite persistence
  for history, stats and Telegram update offset.
- One-command Ubuntu/Debian VPS installer (`install.sh`) with systemd.
- Honest supported list: extra-service families are marked, and
  shortano/shortino are shown as not working yet.
- xut helper no longer crashes on missing FlareSolverr/IconCaptcha
  modules and no longer reads the upstream author's env file.
