from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Literal

SupportStatus = Literal["live_bypass", "token_bypass", "analysis_only", "partial", "unsupported"]


@dataclass(frozen=True)
class SupportedSite:
    host: str
    family: str
    status: SupportStatus
    handler: str | None
    command_alias: str
    sample_url: str
    method_summary: str
    solve_time_label: str
    solve_time_seconds_min: float | None = None
    solve_time_seconds_max: float | None = None
    expected_final: str | None = None
    proof: str | None = None
    blockers: tuple[str, ...] = field(default_factory=tuple)
    notes: tuple[str, ...] = field(default_factory=tuple)
    # Extra local service this family needs beyond a fresh install
    # (None = works with just this repo + Chromium/xvfb).
    extra_service: str | None = None


SUPPORTED_SITES: tuple[SupportedSite, ...] = (
    SupportedSite(
        host="link.adlink.click",
        family="link.adlink.click",
        status="live_bypass",
        handler="_handle_adlink_click",
        command_alias="adlink",
        sample_url="https://link.adlink.click/SfRi",
        method_summary="Browserless HTTP to blog.adlink.click, Chromium fallback kept.",
        solve_time_label="±5.5s",
        solve_time_seconds_min=5.5,
        solve_time_seconds_max=5.5,
        expected_final="https://earn-pepe.com/member/shortlinks/verify/ca7c179027eb04abfb79",
        proof="Live engine recheck on 2026-04-28 returned the earn-pepe verify URL via blog-http-fast.",
        notes=("Uses curl_cffi browser impersonation against blog.adlink.click, with live browser fallback retained.",),
    ),
    SupportedSite(
        host="shrinkme.click",
        family="shrinkme.click",
        status="live_bypass",
        handler="_handle_shrinkme",
        command_alias="shrinkme",
        sample_url="https://shrinkme.click/ZTvkQYPJ",
        method_summary="ThemeZon/MrProBlogger direct chain plus downstream timer.",
        solve_time_label="±13.3s",
        solve_time_seconds_min=13.3,
        solve_time_seconds_max=13.3,
        expected_final="https://claimcoin.in/links/back/kPw2COhFxD0pfQuGrXUz",
        proof="Live engine recheck on 2026-04-28 returned the claimcoin links/back URL via mrproblogger-direct.",
        notes=("Uses the ThemeZon/MrProBlogger shortcut and waits the downstream timer before /links/go.",),
    ),
    SupportedSite(
        host="shortano.link",
        family="shortano.link",
        status="partial",
        handler="_handle_shortano_family",
        command_alias="shortano",
        sample_url="https://shortano.link/sOxx",
        method_summary="ClaimCoin-discovered family; direct HTTP is Cloudflare-blocked and solved helper session returns Proxy/VPN.",
        solve_time_label="blocked",
        expected_final=None,
        proof="ClaimCoin /links/go/72 redirected to shortano.link/sOxx on 2026-05-01; direct HTTP/curl_cffi hit Cloudflare, while corrected FlareSolverr session mode solves Cloudflare and reaches Proxy/VPN Detected before downstream form mapping.",
        blockers=("Current VPS/helper egress is rejected by the site as Proxy/VPN after Cloudflare is solved.",),
        notes=("Registered as partial so ClaimCoin can route this family to the shortlink project instead of treating it as unknown.",),
    ),
    SupportedSite(
        host="shortino.link",
        family="shortino.link",
        status="partial",
        handler="_handle_shortano_family",
        command_alias="shortino",
        sample_url="https://shortino.link/",
        method_summary="Expected sibling of shortano.link; awaiting live ClaimCoin alias sample.",
        solve_time_label="blocked",
        expected_final=None,
        proof="Registered from ClaimCoin Shortino wall discovery on 2026-05-01; exact external alias still needs a live /links/go sample.",
        blockers=("Need a live Shortino alias and the same accepted-egress/helper mapping work as shortano.link.",),
        notes=("Uses the same handler boundary as shortano.link until evidence proves a different flow.",),
    ),
    SupportedSite(
        host="ez4short.com",
        family="ez4short.com",
        status="live_bypass",
        handler="_handle_ez4short",
        command_alias="ez4short",
        sample_url="https://ez4short.com/qSyPzeo",
        method_summary="Fast HTTP referer lane via game5s.com to the go-link.",
        solve_time_label="±3.9s",
        solve_time_seconds_min=3.9,
        solve_time_seconds_max=3.9,
        expected_final="https://tesskibidixxx.com",
        proof="User live bot run returned the expected tesskibidixxx target for qSyPzeo.",
        notes=("Fast game5s.com referer lane unlocks the final go-link form for the captured sample.",),
    ),
    SupportedSite(
        host="lnbz.la",
        family="lnbz.la",
        status="live_bypass",
        handler="_handle_lnbz",
        command_alias="lnbz",
        sample_url="https://lnbz.la/Hmvp6",
        method_summary="Browserless article/survey chain to /links/go.",
        solve_time_label="±19.7s",
        solve_time_seconds_min=19.7,
        solve_time_seconds_max=19.7,
        expected_final="https://cryptoearns.com/links/back/AaDZLgKQsnhy423EIS9c",
        proof="Prior live sample reached the cryptoearns links/back oracle through the browserless article chain.",
        notes=("Same-session avnsgames article/survey chain reaches /links/go for the captured sample.",),
    ),
    SupportedSite(
        host="oii.la",
        family="oii.la",
        status="token_bypass",
        handler="_handle_token_landing",
        command_alias="oii",
        sample_url="https://oii.la/BW8ntz",
        method_summary="Token-tail extraction; live captcha/timer completion not proven.",
        solve_time_label="±1.8s",
        solve_time_seconds_min=1.8,
        solve_time_seconds_max=1.8,
        expected_final="https://onlyfaucet.com/links/back/vYal1NZ2dtDFTr5cXqUi/LTC/208faecab92bd6cc094014e046df165d",
        proof="User live bot run returned the onlyfaucet links/back URL from token extraction.",
        notes=("Token-tail extraction works, but the live Turnstile/timer completion lane is not yet proven.",),
    ),
    SupportedSite(
        host="tpi.li",
        family="tpi.li",
        status="token_bypass",
        handler="_handle_token_landing",
        command_alias="tpi",
        sample_url="https://tpi.li/Dd5xka",
        method_summary="Token-tail extraction; live captcha/timer completion not proven.",
        solve_time_label="±1.8s",
        solve_time_seconds_min=1.8,
        solve_time_seconds_max=1.8,
        expected_final="https://99faucet.com/links/back/haBKjYrugRxDIVCpGqMo",
        proof="User live bot run returned the 99faucet links/back URL from token extraction.",
        notes=("Shares the token-tail family with oii.la; final captcha completion is not yet proven.",),
    ),
    SupportedSite(
        host="aii.sh",
        family="aii.sh",
        status="live_bypass",
        handler="_handle_cloud_theme",
        command_alias="aii",
        sample_url="https://aii.sh/",
        method_summary="cloud_theme blog-step chain: /b/ POST, blog form steps, /links/go, one-time /r/ hop. Landing Turnstile is not verified server-side.",
        solve_time_label="\u00b152s",
        solve_time_seconds_min=45.0,
        solve_time_seconds_max=60.0,
        expected_final="https://get-to.link/\u2026",
        proof="Fresh sample link proven live 2026-12-18: full chain returned the get-to.link final destination. The old token-tail extraction no longer works (final URL removed from the hidden token).",
        notes=("Server-enforced timers: alias return POST needs the landing timestamp ~36s old, /links/go needs ~16s after the go-link page.",),
    ),
    SupportedSite(
        host="xut.io",
        family="autodime.cwsafelinkphp",
        status="live_bypass",
        handler="_handle_autodime_cwsafelink",
        command_alias="xut",
        sample_url="https://xut.io/hd7AOJ",
        method_summary="Browser lane: Autodime IconCaptcha -> gamescrate -> xut Step 6, final href without clicking.",
        solve_time_label="±97-109s",
        solve_time_seconds_min=97.0,
        solve_time_seconds_max=109.0,
        expected_final="http://tesskibidixxx.com",
        proof="Live helper verified xut -> autodime/IconCaptcha -> gamescrate Step 5 -> xut Step 6 -> Get Link -> http://tesskibidixxx.com/.",
        notes=(
            "IconCaptcha can still be flaky, so the helper keeps retries and structured failure facts.",
            "The final host currently resolves to browser NXDOMAIN, but the shortlink final href is live-proven.",
        ),
    ),
    SupportedSite(
        host="cuty.io",
        family="cuty.io",
        status="live_bypass",
        handler="_handle_cuty",
        command_alias="cuty",
        sample_url="https://cuty.io/AfaX6jx",
        method_summary="HTTP Cuttlinks form chain + local Turnstile solver, VHit skip default.",
        solve_time_label="±54-76s",
        solve_time_seconds_min=53.8,
        solve_time_seconds_max=76.2,
        expected_final="https://google.com",
        proof="Live engine recheck on 2026-04-30 returned google.com through the HTTP fast helper with redirects disabled on final submit.",
        notes=("HTTP helper is primary; VHit replay is opt-in; CDP browser fallback is disabled by default and can be re-enabled with SHORTLINK_BYPASS_CUTY_BROWSER_FALLBACK=1.",),
    ),
    SupportedSite(
        host="gplinks.co",
        family="gplinks.co",
        status="live_bypass",
        handler="_handle_gplinks",
        command_alias="gplinks",
        sample_url="https://gplinks.co/YVTC",
        method_summary="Browser PowerGam 3-step ledger + final Turnstile callback.",
        solve_time_label="±149-150s",
        solve_time_seconds_min=148.6,
        solve_time_seconds_max=150.3,
        expected_final="http://tesskibidixxx.com",
        proof="Live engine recheck on 2026-04-28 returned http://tesskibidixxx.com/ through the browser PowerGam + final Turnstile callback lane.",
        notes=("Uses live browser PowerGam steps, scroll/verify handling, local Turnstile solver, and the page's own final Get Link href oracle.",),
    ),
    SupportedSite(
        host="sfl.gl",
        family="sfl.gl",
        status="live_bypass",
        handler="_handle_sfl",
        command_alias="sfl",
        sample_url="https://sfl.gl/18PZXXI9",
        method_summary="WARP proxy fallback + SafelinkU API flow.",
        solve_time_label="±13.1s",
        solve_time_seconds_min=13.1,
        solve_time_seconds_max=13.1,
        expected_final="https://google.com",
        proof="Live engine recheck on 2026-04-28 returned google.com through WARP proxy fallback and SafelinkU API flow.",
        notes=("Direct VPS egress is Cloudflare-blocked, so this handler falls back to the local WARP proxy at 127.0.0.1:40000.",),
    ),
    SupportedSite(
        host="exe.io",
        family="exe.io",
        status="live_bypass",
        handler="_handle_exe",
        command_alias="exe",
        sample_url="https://exe.io/vkRI1",
        method_summary="HTTP Exeygo form chain + local Turnstile solver.",
        solve_time_label="±61-72s",
        solve_time_seconds_min=60.6,
        solve_time_seconds_max=72.2,
        expected_final="https://google.com",
        proof="Live engine recheck on 2026-04-30 followed exe.io -> exeygo.com, solved Turnstile, submitted go-link with redirects disabled, and preserved the complete downstream Location URL.",
        notes=("Uses the same local Turnstile solver API as cuty, then submits the exeygo go-link form in the same browser context.",),
    ),
    SupportedSite(
        host="liteshort.com",
        family="liteshort.com",
        status="live_bypass",
        handler="_handle_liteshort",
        command_alias="liteshort",
        sample_url="https://liteshort.com/",
        method_summary="WP SafeLink blog-step loop (form#rtg, 5s timers) to link.liteshort.com, then AdlinkFly /links/go with captcha disabled.",
        solve_time_label="\u00b120-35s",
        solve_time_seconds_min=20.0,
        solve_time_seconds_max=35.0,
        expected_final="https://get-to.link/\u2026",
        proof="Fresh sample link proven live 2026-12-18 end-to-end through the engine in 21.4s: final host get-to.link.",
        notes=("Blog pool rotates; the handler follows the redirect generically and never hardcodes the blog host. link.liteshort.com/<alias> also works as a direct entry.",),
    ),
    SupportedSite(
        host="srnky.com",
        family="srnky.com",
        status="partial",
        handler="_handle_cloud_theme",
        command_alias="srnky",
        sample_url="https://srnky.com/",
        method_summary="Same cloud_theme landing as aii.sh, but the configured blog step is a dead ad redirect (taboola) with no safelink form.",
        solve_time_label="blocked",
        proof="Fresh sample probed live 2026-12-18: /b/ POST 307s to advertisingcamps taboola landing, which 302s to taboola.com; constructed return POSTs loop back to captcha at every timer age. Re-probed from a throwaway Linode VPS egress 2026-12-18: same BLOG_STEP_DEAD (taboola).",
        blockers=("Blog step dead/misconfigured on the site side; no safelink form ever renders.",),
        notes=("Handler attempts the cloud_theme chain and fails cleanly with BLOG_STEP_DEAD if the blog is ever fixed.",),
    ),
    SupportedSite(
        host="oii.io",
        family="oii.io",
        status="partial",
        handler="_handle_oii_io",
        command_alias="oiiio",
        sample_url="https://oii.io/",
        method_summary="CakePHP AdlinkFly with server-enforced hCaptcha, then interstitial + /links/go. Not the oii.la token family.",
        solve_time_label="blocked",
        proof="Fresh sample probed live 2026-12-18: POST without h-captcha-response loops back with 'The CAPTCHA was incorrect'; direct /links/go is rejected. Re-probed from a throwaway Linode VPS egress 2026-12-18: same HCAPTCHA_SOLVER_REQUIRED.",
        blockers=("Needs an hCaptcha-capable local solver (SHORTLINK_BYPASS_OII_HCAPTCHA_SOLVER_URL).",),
    ),
    SupportedSite(
        host="shrtslug.biz",
        family="shrtslug.biz",
        status="partial",
        handler="_handle_shrtslug",
        command_alias="shrtslug",
        sample_url="https://shrtslug.biz/",
        method_summary="ShrtFly bridge: step 1 free after adblock-probe fetch, step 2 blog article enforces Turnstile, then speed_token steps.",
        solve_time_label="blocked",
        proof="Fresh sample probed live 2026-12-18: step 1 verify succeeded after probe fetch; step 2 Turnstile enforced (empty/fake token rejected). Final step not yet proven. Re-probed from a throwaway Linode VPS egress 2026-12-18: same TURNSTILE_SOLVER_REQUIRED at step 2.",
        blockers=("Needs a local Turnstile solver for step 2; end-to-end chain unproven until a solver run completes it.",),
    ),
    SupportedSite(
        host="fc-lc.xyz",
        family="fc-lc.xyz",
        status="partial",
        handler="_handle_fc_lc",
        command_alias="fclc",
        sample_url="https://fc-lc.xyz/",
        method_summary="fc.lc alias domain; Cloudflare managed challenge on every lane tried, captcha form behind it.",
        solve_time_label="blocked",
        proof="Fresh sample probed live 2026-12-18: 403 cf-mitigated challenge via requests, curl_cffi, http, www and HEAD; re-probed from a throwaway Linode VPS (London) egress the same day: still CLOUDFLARE_CHALLENGE in 0.7s.",
        blockers=("Cloudflare managed challenge needs a browser/FlareSolverr-class session, then a captcha.",),
    ),
    SupportedSite(
        host="shrinki.cc",
        family="shrinki.cc",
        status="partial",
        handler="_handle_shrinkme",
        command_alias="shrinki",
        sample_url="https://shrinki.cc/",
        method_summary="ShrinkMe.io short domain; Turnstile captcha page (10s counter), then go-link chain. Solver hook wired, end-to-end unproven.",
        solve_time_label="blocked",
        proof="Local egress 2026-12-18: Cloudflare challenge. Throwaway Linode VPS egress same day: landing reached in 1.2s, Turnstile captcha_type with sitekey in app_vars, POST without cf-turnstile-response loops back (enforced server-side).",
        blockers=("Needs a local Turnstile solver (SHORTLINK_BYPASS_SHRINKI_TURNSTILE_SOLVER_URL); chain after captcha unproven until a solver run completes it.",),
    ),
    SupportedSite(
        host="icutlink.com",
        family="icutlink.com",
        status="partial",
        handler="_handle_icutlink",
        command_alias="icutlink",
        sample_url="https://icutlink.com/",
        method_summary="AdlinkFly CakePHP form to tracking.eu.org/out.php gated by a custom number-select captcha (ic-challenges.js fills hidden ct).",
        solve_time_label="blocked",
        proof="Local egress 2026-12-18: HTTPS resets/Cloudflare. Throwaway Linode VPS egress same day: landing 200 in 1.8s, form + custom challenge script mapped.",
        blockers=("Needs a browser lane to solve the number-select captcha, then replay the tracking.eu.org/out.php chain.",),
    ),
)

# Families that need an extra local service beyond a fresh install.
# Honest status: do not advertise these as working out of the box.
EXTRA_SERVICES: dict[str, str] = {
    "cuty.io": "a local Turnstile solver",
    "exe.io": "a local Turnstile solver",
    "gplinks.co": "a local Turnstile solver + Chromium",
    "sfl.gl": "a WARP proxy fallback",
    "xut.io": "an IconCaptcha solver + FlareSolverr + Chromium",
    "shrtslug.biz": "a local Turnstile solver",
    "shrinki.cc": "a local Turnstile solver",
    "icutlink.com": "a browser lane for its custom captcha",
    "oii.io": "a local hCaptcha solver",
}

SUPPORTED_SITES = tuple(
    SupportedSite(**{**site.__dict__, "extra_service": EXTRA_SERVICES.get(site.host)})
    for site in SUPPORTED_SITES
)

STATUS_LABELS: dict[SupportStatus, str] = {
    "live_bypass": "Live bypass",
    "token_bypass": "Token bypass",
    "analysis_only": "Analysis/token extraction",
    "partial": "Partial / needs more work",
    "unsupported": "Unsupported / not implemented yet",
}

LIVE_BYPASS_HOSTS = {site.host for site in SUPPORTED_SITES if site.status == "live_bypass"}


@dataclass(frozen=True)
class SupportedSiteDisplayGroup:
    rank: int
    hosts: tuple[str, ...]
    solve_time_label: str
    method_summary: str


SUPPORTED_SITE_DISPLAY_GROUPS: tuple[SupportedSiteDisplayGroup, ...] = (
    SupportedSiteDisplayGroup(1, ("oii.la", "tpi.li"), "\u00b11.8s", "token-tail extraction"),
    SupportedSiteDisplayGroup(2, ("ez4short.com",), "\u00b13.9s", "fast HTTP referer via game5s.com"),
    SupportedSiteDisplayGroup(3, ("link.adlink.click",), "\u00b15.5s", "browserless HTTP to blog.adlink.click"),
    SupportedSiteDisplayGroup(4, ("sfl.gl",), "\u00b113.1s", "WARP proxy + SafelinkU API flow"),
    SupportedSiteDisplayGroup(5, ("shrinkme.click",), "\u00b113.3s", "MrProBlogger direct chain + timer"),
    SupportedSiteDisplayGroup(6, ("lnbz.la",), "\u00b119.7s", "browserless article/survey chain"),
    SupportedSiteDisplayGroup(7, ("liteshort.com",), "\u00b120-35s", "WP SafeLink blog steps + /links/go"),
    SupportedSiteDisplayGroup(8, ("aii.sh",), "\u00b152s", "cloud_theme blog steps + /links/go"),
    SupportedSiteDisplayGroup(9, ("cuty.io",), "\u00b154-76s", "HTTP Cuttlinks chain + Turnstile solver, browser fallback off by default"),
    SupportedSiteDisplayGroup(10, ("exe.io",), "\u00b161-72s", "HTTP Exeygo chain + Turnstile solver"),
    SupportedSiteDisplayGroup(11, ("xut.io",), "\u00b197-109s", "browser IconCaptcha + gamescrate + final href"),
    SupportedSiteDisplayGroup(12, ("gplinks.co",), "\u00b1149-150s", "browser PowerGam ledger + Turnstile callback"),
)


def sites_by_status(status: SupportStatus) -> list[SupportedSite]:
    return [site for site in SUPPORTED_SITES if site.status == status]


def registry_as_dicts() -> list[dict[str, object]]:
    data: list[dict[str, object]] = []
    for site in SUPPORTED_SITES:
        item = asdict(site)
        item["blockers"] = list(site.blockers)
        item["notes"] = list(site.notes)
        data.append(item)
    return data


def display_groups_as_dicts() -> list[dict[str, object]]:
    data: list[dict[str, object]] = []
    for group in SUPPORTED_SITE_DISPLAY_GROUPS:
        item = asdict(group)
        item["hosts"] = list(group.hosts)
        data.append(item)
    return data


def supported_timing_lines(include_methods: bool = False) -> list[str]:
    lines: list[str] = []
    for group in SUPPORTED_SITE_DISPLAY_GROUPS:
        hosts = " / ".join(group.hosts)
        line = f"{group.rank}. {hosts} {group.solve_time_label}"
        if include_methods:
            line = f"{line} - {group.method_summary}"
        lines.append(line)
    return lines


def status_lines() -> list[str]:
    return ["Supported sites + expected times:", *supported_timing_lines()]
