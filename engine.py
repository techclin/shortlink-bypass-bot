from __future__ import annotations

import base64
import json
import os
import re
import subprocess
import sys
import time
import uuid
from dataclasses import asdict, dataclass, field
from html import unescape
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlencode, unquote, urljoin, urlparse

import requests
from bs4 import BeautifulSoup

try:
    from curl_cffi import requests as curl_requests
except Exception:
    curl_requests = None

PROJECT_ROOT = Path(__file__).resolve().parent
WORKSPACE_ROOT = PROJECT_ROOT.parent.parent
DEFAULT_TIMEOUT = 30
ADLINK_BROWSER_TIMEOUT = int(os.getenv("SHORTLINK_BYPASS_ADLINK_BROWSER_TIMEOUT", "240"))
ADLINK_HTTP_IMPERSONATE = os.getenv("SHORTLINK_BYPASS_ADLINK_IMPERSONATE", "chrome136")
ADLINK_LIVE_HELPER = os.getenv("SHORTLINK_BYPASS_ADLINK_HELPER", str(PROJECT_ROOT / "adlink_live_browser.py"))
HELPER_PYTHON = os.getenv("SHORTLINK_BYPASS_HELPER_PYTHON", sys.executable)
HELPER_PYTHONPATH = os.getenv("SHORTLINK_BYPASS_HELPER_PYTHONPATH", "")
XUT_BROWSER_TIMEOUT = int(os.getenv("SHORTLINK_BYPASS_XUT_BROWSER_TIMEOUT", "300"))
XUT_LIVE_ATTEMPTS = int(os.getenv("SHORTLINK_BYPASS_XUT_ATTEMPTS", "3"))
XUT_LIVE_HELPER = os.getenv("SHORTLINK_BYPASS_XUT_HELPER", str(PROJECT_ROOT / "xut_live_browser.py"))
XUT_HELPER_PYTHON = os.getenv("SHORTLINK_BYPASS_XUT_HELPER_PYTHON", HELPER_PYTHON)
XUT_HELPER_PYTHONPATH = os.getenv("SHORTLINK_BYPASS_XUT_HELPER_PYTHONPATH", "")
CUTY_BROWSER_TIMEOUT = int(os.getenv("SHORTLINK_BYPASS_CUTY_BROWSER_TIMEOUT", "240"))
CUTY_LIVE_HELPER = os.getenv("SHORTLINK_BYPASS_CUTY_HELPER", str(PROJECT_ROOT / "cuty_live_browser.py"))
CUTY_HELPER_PYTHON = os.getenv("SHORTLINK_BYPASS_CUTY_HELPER_PYTHON", HELPER_PYTHON)
CUTY_HELPER_PYTHONPATH = os.getenv("SHORTLINK_BYPASS_CUTY_HELPER_PYTHONPATH", "")
CUTY_TURNSTILE_SOLVER_URL = os.getenv("SHORTLINK_BYPASS_CUTY_TURNSTILE_SOLVER_URL", "http://127.0.0.1:5000")
CUTY_HTTP_FAST_TIMEOUT = int(os.getenv("SHORTLINK_BYPASS_CUTY_HTTP_FAST_TIMEOUT", "160"))
CUTY_HTTP_FAST_HELPER = os.getenv("SHORTLINK_BYPASS_CUTY_HTTP_FAST_HELPER", str(PROJECT_ROOT / "cuty_http_fast.py"))
CUTY_HTTP_FAST_PYTHON = os.getenv("SHORTLINK_BYPASS_CUTY_HTTP_FAST_PYTHON", HELPER_PYTHON)
CUTY_HTTP_FAST_PYTHONPATH = os.getenv("SHORTLINK_BYPASS_CUTY_HTTP_FAST_PYTHONPATH", "")
CUTY_BROWSER_FALLBACK_ENABLED = os.getenv("SHORTLINK_BYPASS_CUTY_BROWSER_FALLBACK", "0").strip().lower() not in {"0", "false", "no", "off"}
EXE_BROWSER_TIMEOUT = int(os.getenv("SHORTLINK_BYPASS_EXE_BROWSER_TIMEOUT", "240"))
EXE_LIVE_HELPER = os.getenv("SHORTLINK_BYPASS_EXE_HELPER", str(PROJECT_ROOT / "exe_live_browser.py"))
EXE_HELPER_PYTHON = os.getenv("SHORTLINK_BYPASS_EXE_HELPER_PYTHON", HELPER_PYTHON)
EXE_HELPER_PYTHONPATH = os.getenv("SHORTLINK_BYPASS_EXE_HELPER_PYTHONPATH", "")
EXE_TURNSTILE_SOLVER_URL = os.getenv("SHORTLINK_BYPASS_EXE_TURNSTILE_SOLVER_URL", CUTY_TURNSTILE_SOLVER_URL)
EXE_HTTP_FAST_TIMEOUT = int(os.getenv("SHORTLINK_BYPASS_EXE_HTTP_FAST_TIMEOUT", "160"))
EXE_HTTP_FAST_HELPER = os.getenv("SHORTLINK_BYPASS_EXE_HTTP_FAST_HELPER", str(PROJECT_ROOT / "exe_http_fast.py"))
EXE_HTTP_FAST_PYTHON = os.getenv("SHORTLINK_BYPASS_EXE_HTTP_FAST_PYTHON", HELPER_PYTHON)
EXE_HTTP_FAST_PYTHONPATH = os.getenv("SHORTLINK_BYPASS_EXE_HTTP_FAST_PYTHONPATH", "")
GPLINKS_BROWSER_TIMEOUT = int(os.getenv("SHORTLINK_BYPASS_GPLINKS_BROWSER_TIMEOUT", "340"))
GPLINKS_LIVE_HELPER = os.getenv("SHORTLINK_BYPASS_GPLINKS_HELPER", str(PROJECT_ROOT / "gplinks_live_browser.py"))
GPLINKS_HELPER_PYTHON = os.getenv("SHORTLINK_BYPASS_GPLINKS_HELPER_PYTHON", HELPER_PYTHON)
GPLINKS_HELPER_PYTHONPATH = os.getenv("SHORTLINK_BYPASS_GPLINKS_HELPER_PYTHONPATH", "")
GPLINKS_TURNSTILE_SOLVER_URL = os.getenv("SHORTLINK_BYPASS_GPLINKS_TURNSTILE_SOLVER_URL", CUTY_TURNSTILE_SOLVER_URL)
GPLINKS_HTTP_FAST_TIMEOUT = int(os.getenv("SHORTLINK_BYPASS_GPLINKS_HTTP_FAST_TIMEOUT", "90"))
GPLINKS_HTTP_FAST_HELPER = os.getenv("SHORTLINK_BYPASS_GPLINKS_HTTP_FAST_HELPER", str(PROJECT_ROOT / "gplinks_http_fast.py"))
GPLINKS_HTTP_FAST_PYTHON = os.getenv("SHORTLINK_BYPASS_GPLINKS_HTTP_FAST_PYTHON", HELPER_PYTHON)
GPLINKS_HTTP_FAST_PYTHONPATH = os.getenv("SHORTLINK_BYPASS_GPLINKS_HTTP_FAST_PYTHONPATH", "")
GPLINKS_HTTP_FAST_ENABLED = os.getenv("SHORTLINK_BYPASS_GPLINKS_HTTP_FAST", "1").strip().lower() in {"1", "true", "yes", "on"}
# cloud_theme family (aii.sh / srnky.com): server-enforced blog timers.
# Proven 2026-12-18 on aii.sh: alias return POST needs c_t age >= ~36s and
# /links/go needs >= ~16s after the go-link page renders.
CLOUD_THEME_STEP_WAIT = float(os.getenv("SHORTLINK_BYPASS_CLOUD_THEME_STEP_WAIT", "12"))
CLOUD_THEME_ALIAS_MIN_AGE = float(os.getenv("SHORTLINK_BYPASS_CLOUD_THEME_ALIAS_MIN_AGE", "36"))
CLOUD_THEME_GO_WAIT = float(os.getenv("SHORTLINK_BYPASS_CLOUD_THEME_GO_WAIT", "16"))
SHRTSLUG_TURNSTILE_SOLVER_URL = os.getenv(
    "SHORTLINK_BYPASS_SHRTSLUG_TURNSTILE_SOLVER_URL", CUTY_TURNSTILE_SOLVER_URL
)
SHRINKI_TURNSTILE_SOLVER_URL = os.getenv(
    "SHORTLINK_BYPASS_SHRINKI_TURNSTILE_SOLVER_URL", CUTY_TURNSTILE_SOLVER_URL
)
OII_HCAPTCHA_SOLVER_URL = os.getenv("SHORTLINK_BYPASS_OII_HCAPTCHA_SOLVER_URL", "")
DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/135.0.0.0 Safari/537.36"
    )
}
URL_RE = re.compile(r"https?://[^\s'\"<>]+")


@dataclass
class BypassResult:
    status: int
    input_url: str
    family: str
    message: str
    bypass_url: str | None = None
    stage: str | None = None
    facts: dict[str, Any] = field(default_factory=dict)
    blockers: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class ShortlinkBypassEngine:
    def __init__(self, timeout: int = DEFAULT_TIMEOUT):
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update(DEFAULT_HEADERS)

    def analyze(self, url: str) -> BypassResult:
        host = urlparse(url).netloc.lower()
        parsed = urlparse(url)
        if host == "xut.io" or host.endswith(".xut.io"):
            return self._handle_autodime_cwsafelink(url)
        if host == "autodime.com" and parsed.path.startswith("/cwsafelinkphp/go.php"):
            return self._handle_autodime_cwsafelink(url)
        token_landing_hosts = {"oii.la", "tpi.li"}
        if host in token_landing_hosts or any(host.endswith(f".{item}") for item in token_landing_hosts):
            family = next(item for item in token_landing_hosts if host == item or host.endswith(f".{item}"))
            return self._handle_token_landing(url, family)
        # cloud_theme blog-step family. aii.sh proven live 2026-12-18;
        # srnky.com shares the landing shape but its blog step is dead,
        # so the handler fails cleanly with a named blocker.
        cloud_theme_hosts = {"aii.sh", "srnky.com"}
        if host in cloud_theme_hosts or any(host.endswith(f".{item}") for item in cloud_theme_hosts):
            family = next(item for item in cloud_theme_hosts if host == item or host.endswith(f".{item}"))
            return self._handle_cloud_theme(url, family)
        if host == "liteshort.com" or host.endswith(".liteshort.com"):
            return self._handle_liteshort(url)
        if host == "shrtslug.biz" or host.endswith(".shrtslug.biz"):
            return self._handle_shrtslug(url)
        if host == "oii.io" or host.endswith(".oii.io"):
            return self._handle_oii_io(url)
        if host in {"fc-lc.xyz", "fc.lc"} or host.endswith(".fc-lc.xyz") or host.endswith(".fc.lc"):
            return self._handle_fc_lc(url)
        if host == "icutlink.com" or host.endswith(".icutlink.com"):
            return self._handle_icutlink(url)
        if host == "shrinkme.click" or host.endswith(".shrinkme.click"):
            return self._handle_shrinkme(url)
        # shrinki.cc is ShrinkMe.io's short domain (shrinkme.io redirects
        # to it). Same handler, registered partial until a VPS-egress run
        # proves it past the Cloudflare challenge seen 2026-12-18.
        if host in {"shrinki.cc", "shrinkme.io"} or host.endswith(".shrinki.cc") or host.endswith(".shrinkme.io"):
            return self._handle_shrinkme(url, family="shrinki.cc")
        if host in {"shortano.link", "shortino.link"} or host.endswith(".shortano.link") or host.endswith(".shortino.link"):
            return self._handle_shortano_family(url)
        if host == "link.adlink.click" or host.endswith(".adlink.click"):
            return self._handle_adlink_click(url)
        if host == "sfl.gl" or host.endswith(".sfl.gl"):
            return self._handle_sfl(url)
        if host == "gplinks.co" or host.endswith(".gplinks.co"):
            return self._handle_gplinks(url)
        if host == "ez4short.com" or host.endswith(".ez4short.com"):
            return self._handle_ez4short(url)
        if host == "cuty.io" or host.endswith(".cuty.io") or host == "cuttlinks.com" or host.endswith(".cuttlinks.com"):
            return self._handle_cuty(url)
        if host == "lnbz.la" or host.endswith(".lnbz.la"):
            return self._handle_lnbz(url)
        if host == "exe.io" or host.endswith(".exe.io") or host == "exeygo.com" or host.endswith(".exeygo.com"):
            return self._handle_exe(url)
        return BypassResult(
            status=0,
            input_url=url,
            family="unknown",
            message="UNSUPPORTED_FAMILY",
            blockers=[f"host {host} belum ada handler khusus"],
        )

    def _get(self, url: str) -> requests.Response:
        return self.session.get(url, timeout=self.timeout, allow_redirects=True)

    def _new_impersonated_session(self):
        if curl_requests is None:
            raise RuntimeError("curl_cffi is not installed")
        session = curl_requests.Session(impersonate=ADLINK_HTTP_IMPERSONATE)
        # Do not override User-Agent: it must match the impersonated
        # browser fingerprint or Cloudflare challenges the mismatch.
        session.headers.update({
            "Accept": "text/html,application/xhtml+xml,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
            "Upgrade-Insecure-Requests": "1",
        })
        return session

    def _cookie_names(self) -> list[str]:
        return sorted({cookie.name for cookie in self.session.cookies})

    def _common_facts(self, response: requests.Response, soup: BeautifulSoup) -> dict[str, Any]:
        return {
            "final_url": response.url,
            "status_code": response.status_code,
            "title": (soup.title.string.strip() if soup.title and soup.title.string else None),
            "cookie_names": self._cookie_names(),
        }

    def _common_facts_for_session(self, response: Any, soup: BeautifulSoup, session: Any) -> dict[str, Any]:
        cookie_names: list[str] = []
        jar = getattr(getattr(session, "cookies", None), "jar", [])
        try:
            cookie_names = sorted({cookie.name for cookie in jar})
        except Exception:
            cookie_names = []
        return {
            "final_url": response.url,
            "status_code": response.status_code,
            "title": (soup.title.string.strip() if soup.title and soup.title.string else None),
            "cookie_names": cookie_names,
        }

    def _handle_autodime_cwsafelink(self, url: str) -> BypassResult:
        parsed = urlparse(url)
        host = parsed.netloc.lower()
        family = "autodime.cwsafelinkphp"
        facts: dict[str, Any] = {
            "entry_mode": "xut-wrapper" if host == "xut.io" or host.endswith(".xut.io") else "direct-go-url",
            "entry_host": host,
            "entry_path": parsed.path,
            "entry_query": parsed.query,
        }

        try:
            if facts["entry_mode"] == "xut-wrapper":
                entry = self.session.get(url, timeout=self.timeout, allow_redirects=False)
                facts["entry_status"] = entry.status_code
                facts["entry_redirect"] = self._clean_url(entry.headers.get("location", "")) or None
                facts["cookie_names_after_entry"] = self._cookie_names()
                go_url = facts["entry_redirect"] or ""
                referer = url
            else:
                go_url = url
                referer = url

            if not go_url:
                return BypassResult(
                    status=0,
                    input_url=url,
                    family=family,
                    message="ENTRY_REDIRECT_MISSING",
                    stage="entry-wrapper",
                    facts=facts,
                    blockers=["entry wrapper tidak memberi redirect ke lane go.php yang diharapkan"],
                )

            go = self.session.get(
                go_url,
                headers={"Referer": referer},
                timeout=self.timeout,
                allow_redirects=False,
            )
        except Exception as exc:
            return BypassResult(
                status=0,
                input_url=url,
                family=family,
                message="REQUEST_FAILED",
                stage="entry-wrapper",
                facts=facts,
                blockers=[str(exc)],
            )

        facts["go_url"] = go_url
        facts["go_status"] = go.status_code
        facts["go_redirect"] = self._clean_url(go.headers.get("location", "")) or None
        facts["cookie_names_after_go"] = self._cookie_names()

        fexkomin = self.session.cookies.get("fexkomin") or ""
        if fexkomin:
            facts["fexkomin_claims"] = self._decode_signed_json_cookie(fexkomin)

        google_target = self._decode_google_wrapper(facts.get("go_redirect") or "")
        facts["google_target"] = google_target
        home_url = google_target or "https://autodime.com/"

        try:
            home = self.session.get(
                home_url,
                headers={"Referer": "https://www.google.com/"},
                timeout=self.timeout,
                allow_redirects=True,
            )
        except Exception as exc:
            return BypassResult(
                status=0,
                input_url=url,
                family=family,
                message="HOME_FETCH_FAILED",
                stage="google-warmup",
                facts=facts,
                blockers=[str(exc)],
            )

        soup = BeautifulSoup(home.text, "html.parser")
        facts.update(self._common_facts(home, soup))
        runtime = self._extract_runtime_config(home.text)
        facts.update(runtime)

        form = soup.select_one("form#sl-form") or soup
        hidden = self._extract_hidden_inputs(form)
        facts["hidden_inputs"] = hidden
        facts["embedded_urls"] = self._collect_embedded_urls(home.text, hidden)
        facts["iconcaptcha_token_present"] = bool(hidden.get("_iconcaptcha-token"))

        blockers = [
            "step 1 masih berhenti di gate IconCaptcha",
            "hasil final downstream belum bisa diklaim sebelum stepwise captcha flow selesai",
        ]
        notes = [
            "xut.io diperlakukan sebagai wrapper menuju family autodime cwsafelinkphp",
            "warmup chain saat ini sudah bisa dipetakan sampai page Step 1/6 di autodime.com",
        ]

        if runtime.get("captchaProvider") == "iconcaptcha":
            notes.append("runtime gate yang aktif sekarang adalah IconCaptcha dengan countdown 10 detik")
        if facts.get("fexkomin_claims"):
            notes.append("cookie fexkomin membawa step dan sid pendek yang membantu mengikat alias wrapper ke state server")

        live = self._resolve_xut_live(url)
        if live:
            facts["live_helper"] = {k: v for k, v in live.items() if k not in {"facts", "notes", "blockers", "bypass_url"}}
            if isinstance(live.get("facts"), dict):
                facts["live_helper_facts"] = live["facts"]
            if live.get("notes"):
                notes.extend(str(item) for item in live.get("notes", []) if str(item).strip())

            if live.get("status") == 1 and live.get("bypass_url"):
                return BypassResult(
                    status=1,
                    input_url=url,
                    family=family,
                    message=str(live.get("message") or "LIVE_BROWSER_FINAL_OK"),
                    bypass_url=str(live.get("bypass_url")),
                    stage=str(live.get("stage") or "final-bypass"),
                    facts=facts,
                    blockers=list(live.get("blockers") or []),
                    notes=notes,
                )

            live_stage = str(live.get("stage") or "")
            live_message = str(live.get("message") or "")
            if live_stage or live_message:
                merged_blockers = blockers + [str(item) for item in live.get("blockers", []) if str(item).strip()]
                deduped_blockers = list(dict.fromkeys(merged_blockers))
                return BypassResult(
                    status=0,
                    input_url=url,
                    family=family,
                    message=live_message or "LIVE_BROWSER_PROGRESS_ONLY",
                    stage=live_stage or "live-browser-partial",
                    facts=facts,
                    blockers=deduped_blockers,
                    notes=notes,
                )

        return BypassResult(
            status=0,
            input_url=url,
            family=family,
            message="ICONCAPTCHA_STEP1_MAPPED",
            stage="step1-iconcaptcha",
            facts=facts,
            blockers=blockers,
            notes=notes,
        )

    def _handle_oii(self, url: str) -> BypassResult:
        return self._handle_token_landing(url, "oii.la")


    def _handle_exe(self, url: str) -> BypassResult:
        family = "exe.io"
        facts: dict[str, Any] = {}
        try:
            http_fast = self._resolve_exe_http_fast(url)
            if http_fast.get("status") == 1 and http_fast.get("bypass_url"):
                facts["http_fast_helper"] = {k: v for k, v in http_fast.items() if k not in {"timeline", "bypass_url", "blockers", "notes"}}
                return BypassResult(
                    status=1,
                    input_url=url,
                    family=family,
                    message="EXE_HTTP_FAST_OK",
                    bypass_url=str(http_fast.get("bypass_url")),
                    stage=str(http_fast.get("stage") or "http-final"),
                    facts=facts,
                    notes=["exe.io solved through curl_cffi + local Turnstile solver without launching Chrome"],
                )
            if http_fast:
                facts["http_fast_helper"] = {k: v for k, v in http_fast.items() if k not in {"timeline", "blockers", "notes"}}

            session = self._new_impersonated_session()
            parsed = urlparse(url)
            if parsed.netloc.lower() == "exe.io" or parsed.netloc.lower().endswith(".exe.io"):
                entry = session.get(url, timeout=self.timeout, allow_redirects=False)
                facts["entry_status"] = entry.status_code
                facts["entry_redirect"] = self._clean_url(entry.headers.get("location", "")) or None
                gate_url = facts["entry_redirect"] or url
            else:
                gate_url = url
                facts["entry_status"] = None
                facts["entry_redirect"] = gate_url

            first = session.get(gate_url, timeout=self.timeout, allow_redirects=True, headers={"Referer": url})
            first_soup = BeautifulSoup(first.text, "html.parser")
            facts.update(self._common_facts_for_session(first, first_soup, session))
            facts.update(self._extract_runtime_config(first.text))

            before_form = first_soup.select_one("form#before-captcha") or first_soup.find("form")
            if not before_form:
                return BypassResult(
                    status=0,
                    input_url=url,
                    family=family,
                    message="EXE_BEFORE_FORM_NOT_FOUND",
                    stage="entry",
                    facts=facts,
                    blockers=["form before-captcha tidak ditemukan di gate exe/exeygo"],
                )

            before_action = urljoin(first.url, before_form.get("action") or "")
            before_hidden = self._extract_hidden_inputs(before_form)
            facts["before_form_action"] = before_action
            facts["before_hidden_names"] = sorted(before_hidden)

            second = session.post(
                before_action,
                data=before_hidden,
                timeout=self.timeout,
                allow_redirects=True,
                headers={
                    "Origin": f"{urlparse(first.url).scheme}://{urlparse(first.url).netloc}",
                    "Referer": first.url,
                },
            )
            second_soup = BeautifulSoup(second.text, "html.parser")
            facts["second_status"] = second.status_code
            facts["second_url"] = second.url
            facts.update({k: v for k, v in self._extract_runtime_config(second.text).items() if k not in facts or not facts.get(k)})

            link_form = second_soup.select_one("form#link-view")
            if not link_form:
                return BypassResult(
                    status=0,
                    input_url=url,
                    family=family,
                    message="EXE_LINK_FORM_NOT_FOUND",
                    stage="second-gate",
                    facts=facts,
                    blockers=["form link-view tidak ditemukan setelah submit before-captcha"],
                )

            link_hidden = self._extract_hidden_inputs(link_form)
            facts["link_form_action"] = urljoin(second.url, link_form.get("action") or "")
            facts["link_hidden_names"] = sorted(link_hidden)

            live = self._resolve_exe_live(url)
            if live:
                facts["live_helper"] = {k: v for k, v in live.items() if k not in {"timeline", "bypass_url", "blockers", "notes"}}
                if live.get("status") == 1 and live.get("bypass_url"):
                    return BypassResult(
                        status=1,
                        input_url=url,
                        family=family,
                        message=str(live.get("message") or "EXE_LIVE_TURNSTILE_CHAIN_OK"),
                        bypass_url=str(live.get("bypass_url")),
                        stage=str(live.get("stage") or "live-browser-turnstile-go"),
                        facts=facts,
                        notes=["dua tahap CakePHP form + Turnstile + go-link submit live-proven"],
                    )

            return BypassResult(
                status=0,
                input_url=url,
                family=family,
                message="EXE_GATE_MAPPED",
                stage="captcha-gate",
                facts=facts,
                blockers=[
                    "valid Turnstile/reCAPTCHA token diperlukan sebelum final target bisa dibuktikan",
                    "jangan klaim google.com dari snippet referrer randomizer; final harus datang dari post-captcha redirect/body",
                ],
                notes=["dua tahap CakePHP form sudah termap sampai form#link-view"],
            )
        except Exception as exc:
            return BypassResult(
                status=0,
                input_url=url,
                family=family,
                message="REQUEST_FAILED",
                facts=facts,
                blockers=[str(exc)],
            )

    def _resolve_exe_http_fast(self, url: str) -> dict[str, Any]:
        if not (os.path.exists(EXE_HTTP_FAST_HELPER) and os.path.exists(EXE_HTTP_FAST_PYTHON)):
            return {}

        env = os.environ.copy()
        helper_pythonpath_parts = [part for part in [EXE_HTTP_FAST_PYTHONPATH, HELPER_PYTHONPATH] if part]
        if helper_pythonpath_parts:
            existing = env.get("PYTHONPATH", "")
            helper_pythonpath = ":".join(helper_pythonpath_parts)
            env["PYTHONPATH"] = f"{helper_pythonpath}:{existing}" if existing else helper_pythonpath
        try:
            proc = subprocess.run(
                [
                    EXE_HTTP_FAST_PYTHON,
                    EXE_HTTP_FAST_HELPER,
                    url,
                    "--timeout",
                    str(EXE_HTTP_FAST_TIMEOUT),
                    "--solver-url",
                    EXE_TURNSTILE_SOLVER_URL,
                ],
                capture_output=True,
                text=True,
                timeout=EXE_HTTP_FAST_TIMEOUT + 30,
                env=env,
            )
        except subprocess.TimeoutExpired:
            return {"status": 0, "message": "exe HTTP fast timeout", "stage": "http-fast-timeout"}
        except Exception as exc:
            return {"status": 0, "message": str(exc), "stage": "http-fast-error"}

        stdout = (proc.stdout or "").strip()
        if not stdout:
            return {"status": 0, "message": (proc.stderr or "").strip() or f"helper exit {proc.returncode}", "stage": "http-fast-no-output"}
        last_line = stdout.splitlines()[-1]
        try:
            payload = json.loads(last_line)
        except Exception:
            return {"status": 0, "message": (proc.stderr or "").strip() or f"helper output tidak valid: {last_line[:240]}", "stage": "http-fast-invalid-output"}
        if proc.returncode != 0 and not payload.get("message"):
            payload["message"] = f"helper exit {proc.returncode}"
        return payload

    def _handle_token_landing(self, url: str, family: str) -> BypassResult:
        try:
            response = self._get(url)
        except Exception as exc:
            return BypassResult(
                status=0,
                input_url=url,
                family=family,
                message="REQUEST_FAILED",
                blockers=[str(exc)],
            )

        soup = BeautifulSoup(response.text, "html.parser")
        facts = self._common_facts(response, soup)
        config = self._extract_runtime_config(response.text)
        facts.update(config)

        form = None
        for candidate in soup.find_all("form"):
            action = (candidate.get("action") or "").strip()
            if action:
                form = candidate
                break
        hidden = self._extract_hidden_inputs(form or soup)
        facts["form_action"] = (form.get("action") if form else None)
        facts["hidden_inputs"] = hidden

        embedded_urls = self._collect_embedded_urls(response.text, hidden)
        token_target = self._extract_oii_token_target(hidden.get("token", ""))
        # Only strong downstream markers count as an embedded target.
        # Arbitrary embedded URLs are homepages/assets/ads (a fresh
        # aii.sh link once "resolved" to a favicon this way).
        strong_embedded = [
            item for item in embedded_urls
            if any(marker in item for marker in [
                "/links/back/", "/member/shortlinks/verify/",
                "/shortlink.php?", "/shortlink/result/",
            ])
        ]
        preferred = token_target or (strong_embedded[0] if strong_embedded else None)
        facts["embedded_urls"] = embedded_urls
        facts["token_target"] = token_target

        if preferred:
            return BypassResult(
                status=1,
                input_url=url,
                family=family,
                message="TOKEN_TARGET_EXTRACTED" if token_target else "EMBEDDED_TARGET_EXTRACTED",
                bypass_url=preferred,
                stage="token-target" if token_target else "embedded-target",
                facts=facts,
                notes=[
                    "hasil ini berasal dari payload entry page, belum dari eksekusi captcha/timer live",
                    "target terkuat diambil dari hidden token yang didecode" if token_target else "target diambil dari URL embedded di entry page",
                ],
            )

        return BypassResult(
            status=0,
            input_url=url,
            family=family,
            message="CAPTCHA_OR_TOKEN_FLOW_STILL_REQUIRED",
            stage="entry-mapped",
            facts=facts,
            blockers=[
                "belum ada embedded downstream URL yang bisa diangkat dengan yakin",
                "flow live tetap butuh timer + turnstile + verify/back execution",
            ],
        )

    # ------------------------------------------------------------------
    # Fresh families probed live 2026-12-18 (Clinton's sample links)
    # ------------------------------------------------------------------
    def _fresh_session(self):
        """Impersonated session when curl_cffi is available, else plain."""
        try:
            return self._new_impersonated_session()
        except Exception:
            session = requests.Session()
            session.headers.update(DEFAULT_HEADERS)
            return session

    @staticmethod
    def _form_fields(form: Any) -> dict[str, str]:
        fields: dict[str, str] = {}
        if form is None:
            return fields
        for element in form.find_all("input"):
            name = (element.get("name") or "").strip()
            if name:
                fields[name] = element.get("value") or ""
        return fields

    @staticmethod
    def _off_family(url: str, blocked_hosts: set[str]) -> bool:
        parsed = urlparse(url or "")
        host = (parsed.hostname or "").lower()
        if parsed.scheme not in {"http", "https"} or not host:
            return False
        return not any(host == item or host.endswith("." + item) for item in blocked_hosts)

    def _handle_cloud_theme(self, url: str, family: str) -> BypassResult:
        """aii.sh / srnky.com cloud_theme blog-step family.

        Proven live on aii.sh 2026-12-18: the landing Turnstile is not
        verified server-side; POST /b/<alias> 307s to a blog article and
        the form fields must be POSTed through the blog steps (a GET of
        the blog renders no safelink form). Timers are server-enforced:
        the alias return POST needs the landing timestamp to be ~36s
        old and /links/go needs ~16s after the go-link page.
        srnky.com's configured blog is a dead ad redirect, so it fails
        here with a named blocker instead of looping.
        """
        started = time.monotonic()
        facts: dict[str, Any] = {"steps": []}
        # Impersonated session for the whole chain: the one-time /r/
        # hop loops back to the alias for a plain requests session
        # (proven 2026-12-18), curl_cffi passes.
        session = self._fresh_session()
        try:
            landing = session.get(url, timeout=self.timeout)
        except Exception as exc:
            return BypassResult(0, url, family, "REQUEST_FAILED",
                                blockers=[str(exc)], facts=facts)
        soup = BeautifulSoup(landing.text, "html.parser")
        facts.update(self._common_facts_for_session(landing, soup, session))
        if self._is_cloudflare_challenge(landing):
            return BypassResult(0, url, family, "CLOUDFLARE_CHALLENGE",
                                stage="landing", facts=facts,
                                blockers=["Cloudflare challenge on the landing page"])
        form = None
        for candidate in soup.find_all("form"):
            if "/b/" in (candidate.get("action") or ""):
                form = candidate
                break
        if form is None:
            # Older samples carried the final URL inside the hidden
            # token; keep that extraction as a fallback.
            hidden = self._extract_hidden_inputs(soup)
            token_target = self._extract_oii_token_target(hidden.get("token", ""))
            if token_target:
                return BypassResult(1, url, family, "TOKEN_TARGET_EXTRACTED",
                                    bypass_url=token_target, stage="token-target",
                                    facts=facts)
            return BypassResult(0, url, family, "CLOUD_THEME_FORM_NOT_FOUND",
                                stage="landing", facts=facts,
                                blockers=["no /b/ blog-step form on the landing page"])
        fields = self._form_fields(form)
        mysite = (fields.get("mysite") or "").lower()
        action = urljoin(landing.url, form.get("action") or "")
        facts["mysite"] = mysite
        try:
            hop = session.post(action, data=fields, timeout=self.timeout,
                               allow_redirects=False,
                               headers={"Referer": landing.url,
                                        "Origin": f"{urlparse(url).scheme}://{urlparse(url).netloc}"})
        except Exception as exc:
            return BypassResult(0, url, family, "REQUEST_FAILED",
                                stage="blog-redirect", facts=facts,
                                blockers=[str(exc)])
        blog_url = hop.headers.get("location") or ""
        facts["steps"].append({"step": "b-post", "status": hop.status_code,
                               "location_host": urlparse(blog_url).hostname})
        if hop.status_code not in {301, 302, 303, 307, 308} or not blog_url:
            return BypassResult(0, url, family, "BLOG_REDIRECT_MISSING",
                                stage="blog-redirect", facts=facts,
                                blockers=[f"/b/ POST returned {hop.status_code} without a blog redirect"])
        blog_url = urljoin(action, blog_url)
        blog_host = (urlparse(blog_url).hostname or "").lower()
        # POST the landing fields to the blog: this renders the safelink
        # block. A dead blog (srnky -> taboola) redirects away with no
        # form; detect that fast, before any timer waits.
        try:
            page = session.post(blog_url, data=fields, timeout=self.timeout,
                                allow_redirects=False,
                                headers={"Referer": action})
        except Exception as exc:
            return BypassResult(0, url, family, "REQUEST_FAILED",
                                stage="blog-step", facts=facts,
                                blockers=[str(exc)])
        page_url = blog_url
        referer = action
        go_form = None
        for _ in range(5):
            page_soup = BeautifulSoup(page.text or "", "html.parser")
            go_form = page_soup.find("form", id="go-link")
            if go_form is not None:
                break
            step_form = (page_soup.find("form", id="getmylink")
                         or page_soup.find("form", id="nextpage"))
            if step_form is None:
                location = page.headers.get("location") or ""
                return BypassResult(
                    0, url, family, "BLOG_STEP_DEAD", stage="blog-step",
                    facts=facts,
                    blockers=[
                        "blog step rendered no safelink form"
                        + (f" (redirected to {urlparse(location).hostname})" if location else "")
                        + "; the site's configured blog page looks dead/misconfigured",
                    ],
                )
            step_fields = self._form_fields(step_form)
            step_action = urljoin(page_url, step_form.get("action") or page_url)
            is_alias_return = (urlparse(step_action).hostname or "").lower() == family
            wait = CLOUD_THEME_STEP_WAIT
            if is_alias_return:
                # Server gate: landing timestamp must be old enough.
                wait = max(wait, CLOUD_THEME_ALIAS_MIN_AGE - (time.monotonic() - started))
            if wait > 0:
                time.sleep(wait)
            facts["steps"].append({"step": step_form.get("id"),
                                   "action_host": urlparse(step_action).hostname})
            try:
                page = session.post(step_action, data=step_fields,
                                    timeout=self.timeout, allow_redirects=False,
                                    headers={"Referer": page_url})
            except Exception as exc:
                return BypassResult(0, url, family, "REQUEST_FAILED",
                                    stage="blog-step", facts=facts,
                                    blockers=[str(exc)])
            if page.status_code in {301, 302, 303, 307, 308}:
                location = page.headers.get("location") or ""
                if is_alias_return or (urlparse(location).hostname or "").lower() == family:
                    return BypassResult(
                        0, url, family, "ALIAS_RETURN_REJECTED",
                        stage="alias-return", facts=facts,
                        blockers=["alias return POST looped back to the captcha page; "
                                  "blog registration/timer gate not satisfied"],
                    )
                # Follow one redirect as a POST of the same fields (307
                # semantics) so the next safelink form can render.
                page_url = urljoin(step_action, location)
                referer = step_action
                try:
                    page = session.post(page_url, data=step_fields,
                                        timeout=self.timeout, allow_redirects=False,
                                        headers={"Referer": referer})
                except Exception as exc:
                    return BypassResult(0, url, family, "REQUEST_FAILED",
                                        stage="blog-step", facts=facts,
                                        blockers=[str(exc)])
                continue
            referer = page_url
            page_url = step_action
        if go_form is None:
            return BypassResult(0, url, family, "GO_LINK_NOT_REACHED",
                                stage="blog-step", facts=facts,
                                blockers=["blog steps did not reach the go-link page"])
        go_fields = self._form_fields(go_form)
        go_action = urljoin(page_url, go_form.get("action") or "/links/go")
        blocked = {family, mysite, blog_host,
                   "shrinkbixby.com", "shrinkearn.com", "taboola.com"}
        payload: dict[str, Any] = {}
        for attempt in range(2):
            if CLOUD_THEME_GO_WAIT > 0:
                time.sleep(CLOUD_THEME_GO_WAIT)
            try:
                submit = session.post(
                    go_action, data=go_fields, timeout=self.timeout,
                    allow_redirects=False,
                    headers={"Referer": page_url,
                             "Origin": f"{urlparse(page_url).scheme}://{urlparse(page_url).netloc}",
                             "X-Requested-With": "XMLHttpRequest",
                             "Accept": "application/json, text/javascript, */*; q=0.01"},
                )
            except Exception as exc:
                return BypassResult(0, url, family, "REQUEST_FAILED",
                                    stage="links-go", facts=facts,
                                    blockers=[str(exc)])
            payload = self._safe_json(submit)
            facts["steps"].append({"step": "links-go", "attempt": attempt + 1,
                                   "status": submit.status_code,
                                   "result": payload.get("status")})
            if payload.get("status") == "success" and payload.get("url"):
                break
            if "bad request" not in str(payload.get("message") or "").lower():
                break
        result_url = str(payload.get("url") or "")
        if not result_url:
            return BypassResult(0, url, family, "LINKS_GO_FAILED",
                                stage="links-go", facts=facts,
                                blockers=[f"/links/go returned {payload.get('message') or payload.get('status') or 'no url'}"])
        if result_url.startswith(("http://", "https://")):
            if self._off_family(result_url, blocked):
                return BypassResult(1, url, family, "CLOUD_THEME_BYPASS_OK",
                                    bypass_url=self._clean_url(result_url),
                                    stage="links-go", facts=facts)
            return BypassResult(0, url, family, "FINAL_URL_ON_FAMILY",
                                stage="links-go", facts=facts,
                                blockers=["/links/go returned an on-family URL, not a final destination"])
        # One-time /r/<alias>/<hash> hop: read its Location, never follow
        # into the destination itself.
        r_url = urljoin(page_url, result_url)
        try:
            hop = session.get(
                r_url, timeout=self.timeout, allow_redirects=False,
                headers={"Referer": page_url,
                         "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
                         "Upgrade-Insecure-Requests": "1",
                         "Sec-Fetch-Dest": "document",
                         "Sec-Fetch-Mode": "navigate",
                         "Sec-Fetch-Site": "same-origin",
                         "Sec-Fetch-User": "?1"},
            )
        except Exception as exc:
            return BypassResult(0, url, family, "REQUEST_FAILED",
                                stage="r-hop", facts=facts, blockers=[str(exc)])
        final_url = hop.headers.get("location") or ""
        facts["steps"].append({"step": "r-hop", "status": hop.status_code,
                               "location_host": urlparse(final_url).hostname})
        if final_url and self._off_family(final_url, blocked):
            return BypassResult(1, url, family, "CLOUD_THEME_BYPASS_OK",
                                bypass_url=self._clean_url(final_url),
                                stage="r-hop", facts=facts,
                                notes=["final destination read from the one-time /r/ redirect, not followed"])
        return BypassResult(0, url, family, "R_HOP_REJECTED", stage="r-hop",
                            facts=facts,
                            blockers=["/r/ hop did not redirect off-family (expired hash or session mismatch)"])

    def _handle_liteshort(self, url: str) -> BypassResult:
        """liteshort.com WP SafeLink blog-step + AdlinkFly finish.

        Proven live 2026-12-18: alias 307s to a rotating blog
        (no.php/new.php?link=<alias>), the blog sets a link cookie and
        bounces home (sometimes via a fake Google wrapper), then a
        generic form#rtg loop with 5s timers reaches
        link.liteshort.com/<alias>, whose go-link page has captcha
        disabled and POSTs /links/go for the final JSON url.
        """
        family = "liteshort.com"
        facts: dict[str, Any] = {"steps": []}
        session = self._fresh_session()
        parsed = urlparse(url)
        alias = parsed.path.strip("/").split("/")[0]
        try:
            if (parsed.hostname or "").lower() == "link.liteshort.com":
                go_page_url = url
                go_page = session.get(url, timeout=self.timeout)
            else:
                first = session.get(url, timeout=self.timeout, allow_redirects=False)
                location = first.headers.get("location") or ""
                facts["steps"].append({"step": "alias", "status": first.status_code,
                                       "location_host": urlparse(location).hostname})
                if first.status_code not in {301, 302, 303, 307, 308} or not location:
                    return BypassResult(0, url, family, "BLOG_REDIRECT_MISSING",
                                        stage="alias", facts=facts,
                                        blockers=[f"alias returned {first.status_code} without a blog redirect"])
                blog_entry = urljoin(url, location)
                bounce = session.get(blog_entry, timeout=self.timeout,
                                     allow_redirects=False,
                                     headers={"Referer": url})
                home = bounce.headers.get("location") or ""
                # Unwrap the fake Google referer-laundering wrapper.
                unwrapped = self._decode_google_wrapper(home) if home else None
                if unwrapped:
                    home = unwrapped
                if not home:
                    home = blog_entry
                home = urljoin(blog_entry, home)
                facts["steps"].append({"step": "blog-home",
                                       "host": urlparse(home).hostname})
                page = session.get(home, timeout=self.timeout,
                                   headers={"Referer": "https://www.google.com/"})
                page_url = str(getattr(page, "url", home) or home)
                go_page = None
                go_page_url = ""
                for _ in range(8):
                    soup = BeautifulSoup(page.text or "", "html.parser")
                    anchor = None
                    for candidate in soup.find_all("a", href=True):
                        href = urljoin(page_url, candidate["href"])
                        cand = urlparse(href)
                        if (cand.hostname or "").lower() == "link.liteshort.com" \
                                and cand.path.strip("/") == alias:
                            anchor = href
                            break
                    timer = self._extract_numeric_timer(page.text or "", 0)
                    if anchor:
                        if timer > 0:
                            time.sleep(timer + 1)
                        go_page_url = anchor
                        go_page = session.get(anchor, timeout=self.timeout,
                                              headers={"Referer": page_url})
                        # link.liteshort.com intermittently serves a
                        # Cloudflare challenge; a short retry in the
                        # same session often passes.
                        for _retry in range(3):
                            if not self._is_cloudflare_challenge(go_page):
                                break
                            time.sleep(3)
                            go_page = session.get(anchor, timeout=self.timeout,
                                                  headers={"Referer": page_url})
                        break
                    rtg = soup.find("form", id="rtg")
                    if rtg is None:
                        return BypassResult(0, url, family, "SAFELINK_FORM_NOT_FOUND",
                                            stage="blog-step", facts=facts,
                                            blockers=["blog page had neither form#rtg nor the link.liteshort.com anchor"])
                    if timer > 0:
                        time.sleep(timer + 1)
                    action = urljoin(page_url, rtg.get("action") or page_url)
                    facts["steps"].append({"step": "rtg",
                                           "action_host": urlparse(action).hostname,
                                           "timer": timer})
                    page = session.post(action, data=self._form_fields(rtg),
                                        timeout=self.timeout,
                                        headers={"Referer": page_url,
                                                 "Origin": f"https://{urlparse(page_url).netloc}"})
                    page_url = str(getattr(page, "url", action) or action)
                if go_page is None:
                    return BypassResult(0, url, family, "GO_PAGE_NOT_REACHED",
                                        stage="blog-step", facts=facts,
                                        blockers=["safelink loop did not reach link.liteshort.com"])
        except Exception as exc:
            return BypassResult(0, url, family, "REQUEST_FAILED",
                                stage="blog-step", facts=facts, blockers=[str(exc)])
        soup = BeautifulSoup(go_page.text or "", "html.parser")
        go_form = soup.find("form", id="go-link")
        if go_form is None:
            return BypassResult(0, url, family, "GO_LINK_NOT_FOUND",
                                stage="go-page", facts=facts,
                                blockers=["link.liteshort.com page had no form#go-link"])
        config = self._extract_runtime_config(go_page.text or "")
        try:
            counter = float(config.get("counter_value") or 5)
        except (TypeError, ValueError):
            counter = 5.0
        if counter > 0:
            time.sleep(counter + 1)
        go_action = urljoin(go_page_url, go_form.get("action") or "/links/go")
        try:
            submit = session.post(
                go_action, data=self._form_fields(go_form),
                timeout=self.timeout, allow_redirects=False,
                headers={"Referer": go_page_url,
                         "Origin": f"https://{urlparse(go_page_url).netloc}",
                         "X-Requested-With": "XMLHttpRequest",
                         "Accept": "application/json, text/javascript, */*; q=0.01"},
            )
        except Exception as exc:
            return BypassResult(0, url, family, "REQUEST_FAILED",
                                stage="links-go", facts=facts, blockers=[str(exc)])
        payload = self._safe_json(submit)
        final_url = str(payload.get("url") or "")
        facts["steps"].append({"step": "links-go", "status": submit.status_code,
                               "result": payload.get("status")})
        if final_url and self._off_family(final_url, {"liteshort.com"}):
            return BypassResult(1, url, family, "LITESHORT_BYPASS_OK",
                                bypass_url=self._clean_url(final_url),
                                stage="links-go", facts=facts)
        return BypassResult(0, url, family, "LINKS_GO_FAILED",
                            stage="links-go", facts=facts,
                            blockers=[f"/links/go returned {payload.get('message') or payload.get('status') or 'no final url'}"])

    def _handle_shrtslug(self, url: str) -> BypassResult:
        """shrtslug.biz ShrtFly-bridge family.

        Probed live 2026-12-18: step 1 is free once the adblock probe
        URL is fetched; step 2 (blog article) enforces Turnstile, so a
        local Turnstile solver is required and the final step is not
        yet live-proven. Registered partial until a solver run proves
        the end-to-end chain.
        """
        family = "shrtslug.biz"
        facts: dict[str, Any] = {"steps": []}
        session = self._fresh_session()
        page_url = url
        try:
            page = session.get(url, timeout=self.timeout)
        except Exception as exc:
            return BypassResult(0, url, family, "REQUEST_FAILED",
                                stage="landing", facts=facts, blockers=[str(exc)])
        for step in range(6):
            html = page.text or ""
            soup = BeautifulSoup(html, "html.parser")
            form = None
            for candidate in soup.find_all("form"):
                if "api-endpoint/verify" in (candidate.get("action") or ""):
                    form = candidate
                    break
            if form is None:
                return BypassResult(0, url, family, "VERIFY_FORM_NOT_FOUND",
                                    stage=f"step-{step + 1}", facts=facts,
                                    blockers=["no api-endpoint/verify form on the page"])
            fields = self._form_fields(form)
            action = urljoin(page_url, form.get("action") or "")
            # Adblock probe: fetching the probe script URL is what the
            # server checks. Names are randomised per page.
            probe = re.search(r'_PU\s*=\s*"([^"]+)"', html)
            arm = re.search(r'_ARM\s*=\s*"([^"]+)"', html)
            probe_key = re.search(r'_SK\s*=\s*"([^"]+)"', html)
            if probe:
                probe_url = probe.group(1).replace("\\/", "/")
                try:
                    session.get(probe_url, params={"_": int(time.time() * 1000)},
                                timeout=self.timeout,
                                headers={"Referer": page_url})
                except Exception:
                    pass
            turnstile = soup.select_one(".cf-turnstile[data-sitekey]")
            if turnstile is not None or fields.get("action") == "captcha":
                sitekey = turnstile.get("data-sitekey") if turnstile else ""
                token = self._solve_turnstile_token(page_url, sitekey)
                if not token:
                    return BypassResult(
                        0, url, family, "TURNSTILE_SOLVER_REQUIRED",
                        stage=f"step-{step + 1}", facts=facts,
                        blockers=["step enforces Turnstile and no local Turnstile solver answered"],
                    )
                fields["cf-turnstile-response"] = token
                fields["time_spent"] = "15"
                fields["client_signals"] = json.dumps({
                    "wd": 0, "cdc": 0, "plugins": 3, "langs": ["en-US", "en"],
                    "lang": "en-US", "chrome": 1, "webgl": 1, "plat": "Win32",
                    "sw": 1920, "sh": 1080, "touch": 0, "hc": 8, "dm": 8,
                    "mouse": 1, "scroll": 1, "mentropy": 1, "mmoves": 12,
                    "tos": 15000, "tz": "Africa/Lagos", "tzo": -60,
                    "vt": uuid.uuid4().hex, "fp": uuid.uuid4().hex, "batt": 1,
                })
            payload: dict[str, Any] = {}
            for attempt in range(2):
                try:
                    submit = session.post(
                        action, data=fields, timeout=self.timeout,
                        headers={"Referer": page_url,
                                 "Origin": f"{urlparse(page_url).scheme}://{urlparse(page_url).netloc}",
                                 "X-Requested-With": "XMLHttpRequest"},
                    )
                except Exception as exc:
                    return BypassResult(0, url, family, "REQUEST_FAILED",
                                        stage=f"step-{step + 1}", facts=facts,
                                        blockers=[str(exc)])
                payload = self._safe_json(submit)
                if payload.get("status") == "adblock" and arm and probe_key and attempt == 0:
                    try:
                        armed = session.post(
                            arm.group(1).replace("\\/", "/"),
                            data={"_session_key": probe_key.group(1)},
                            timeout=self.timeout,
                            headers={"Referer": page_url},
                        )
                        fresh = (self._safe_json(armed).get("data") or {}).get("url")
                        if fresh:
                            session.get(fresh, timeout=self.timeout,
                                        headers={"Referer": page_url})
                        time.sleep(0.9)
                        continue
                    except Exception:
                        break
                break
            data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
            facts["steps"].append({"step": step + 1,
                                   "host": urlparse(page_url).hostname,
                                   "result": payload.get("status")})
            if payload.get("status") != "success":
                return BypassResult(0, url, family, "VERIFY_FAILED",
                                    stage=f"step-{step + 1}", facts=facts,
                                    blockers=[str(payload.get("data") or payload.get("status") or "verify failed")[:200]])
            final_url = str(data.get("final") or "")
            if final_url and self._off_family(
                    final_url, {"shrtslug.biz", "shrtfly.com", urlparse(page_url).hostname or ""}):
                return BypassResult(1, url, family, "SHRTSLUG_BYPASS_OK",
                                    bypass_url=self._clean_url(final_url),
                                    stage=f"step-{step + 1}", facts=facts)
            next_page = str(data.get("next_page") or "")
            if not next_page:
                return BypassResult(0, url, family, "NEXT_PAGE_MISSING",
                                    stage=f"step-{step + 1}", facts=facts,
                                    blockers=["verify succeeded without final or next_page"])
            try:
                page = session.post(next_page,
                                    data={"speed_token": data.get("speed_token") or ""},
                                    timeout=self.timeout,
                                    headers={"Referer": page_url})
            except Exception as exc:
                return BypassResult(0, url, family, "REQUEST_FAILED",
                                    stage=f"step-{step + 1}", facts=facts,
                                    blockers=[str(exc)])
            page_url = str(getattr(page, "url", next_page) or next_page)
        return BypassResult(0, url, family, "TOO_MANY_STEPS", stage="verify-loop",
                            facts=facts, blockers=["more than 6 verify steps"])

    def _solve_turnstile_token(self, page_url: str, sitekey: str,
                               solver_url: str | None = None) -> str | None:
        if not sitekey:
            return None
        try:
            from cuty_live_browser import solve_turnstile
            return solve_turnstile(solver_url or SHRTSLUG_TURNSTILE_SOLVER_URL,
                                   page_url, sitekey, max(60, self.timeout))
        except Exception:
            return None

    def _handle_oii_io(self, url: str) -> BypassResult:
        """oii.io CakePHP AdlinkFly with server-enforced hCaptcha.

        Probed live 2026-12-18: POST without h-captcha-response loops
        back with "The CAPTCHA was incorrect", and /links/go cannot be
        called directly. Needs an hCaptcha-capable local solver
        (SHORTLINK_BYPASS_OII_HCAPTCHA_SOLVER_URL, same task protocol
        as the Turnstile solver but /hcaptcha). Registered partial
        until a solver run proves the chain. NOTE: oii.io is not the
        oii.la token-tail family.
        """
        family = "oii.io"
        facts: dict[str, Any] = {}
        session = self._fresh_session()
        try:
            page = session.get(url, timeout=self.timeout)
        except Exception as exc:
            return BypassResult(0, url, family, "REQUEST_FAILED",
                                stage="landing", facts=facts, blockers=[str(exc)])
        soup = BeautifulSoup(page.text or "", "html.parser")
        form = soup.find("form", id="link-view")
        widget = soup.select_one(".h-captcha[data-sitekey]")
        sitekey = widget.get("data-sitekey") if widget else ""
        facts["captcha_type"] = "hcaptcha" if widget else None
        if form is None:
            return BypassResult(0, url, family, "LINK_VIEW_FORM_NOT_FOUND",
                                stage="landing", facts=facts,
                                blockers=["no form#link-view on the landing page"])
        token = None
        if OII_HCAPTCHA_SOLVER_URL and sitekey:
            token = self._solve_hcaptcha_token(url, sitekey)
        if not token:
            return BypassResult(
                0, url, family, "HCAPTCHA_SOLVER_REQUIRED", stage="captcha",
                facts=facts,
                blockers=["hCaptcha is enforced server-side and no hCaptcha solver is configured"],
            )
        fields = self._form_fields(form)
        fields["h-captcha-response"] = token
        action = urljoin(url, form.get("action") or url)
        try:
            page = session.post(action, data=fields, timeout=self.timeout,
                                headers={"Referer": url})
        except Exception as exc:
            return BypassResult(0, url, family, "REQUEST_FAILED",
                                stage="captcha", facts=facts, blockers=[str(exc)])
        page_url = str(getattr(page, "url", action) or action)
        soup = BeautifulSoup(page.text or "", "html.parser")
        go_form = soup.find("form", id="go-link")
        if go_form is None:
            return BypassResult(0, url, family, "GO_LINK_NOT_REACHED",
                                stage="interstitial", facts=facts,
                                blockers=["captcha accepted but no form#go-link rendered"])
        config = self._extract_runtime_config(page.text or "")
        try:
            counter = float(config.get("counter_value") or 10)
        except (TypeError, ValueError):
            counter = 10.0
        if counter > 0:
            time.sleep(counter + 1)
        go_action = urljoin(page_url, go_form.get("action") or "/links/go")
        try:
            submit = session.post(go_action, data=self._form_fields(go_form),
                                  timeout=self.timeout, allow_redirects=False,
                                  headers={"Referer": page_url,
                                           "X-Requested-With": "XMLHttpRequest"})
        except Exception as exc:
            return BypassResult(0, url, family, "REQUEST_FAILED",
                                stage="links-go", facts=facts, blockers=[str(exc)])
        payload = self._safe_json(submit)
        final_url = str(payload.get("url") or "")
        if final_url and self._off_family(final_url, {"oii.io"}):
            return BypassResult(1, url, family, "OII_IO_BYPASS_OK",
                                bypass_url=self._clean_url(final_url),
                                stage="links-go", facts=facts)
        location = submit.headers.get("location") or ""
        if location and self._off_family(location, {"oii.io"}):
            return BypassResult(1, url, family, "OII_IO_BYPASS_OK",
                                bypass_url=self._clean_url(location),
                                stage="links-go", facts=facts)
        return BypassResult(0, url, family, "LINKS_GO_FAILED",
                            stage="links-go", facts=facts,
                            blockers=[f"/links/go returned {payload.get('message') or payload.get('status') or 'no final url'}"])

    def _solve_hcaptcha_token(self, page_url: str, sitekey: str) -> str | None:
        """Local solver task protocol: GET /hcaptcha?url&sitekey -> taskId,
        GET /result?id -> {status: ready, solution: {token}}."""
        try:
            task = requests.get(
                f"{OII_HCAPTCHA_SOLVER_URL.rstrip('/')}/hcaptcha",
                params={"url": page_url, "sitekey": sitekey}, timeout=20,
            ).json()
            task_id = task.get("taskId")
            if not task_id:
                return None
            deadline = time.time() + max(60, self.timeout)
            while time.time() < deadline:
                result = requests.get(
                    f"{OII_HCAPTCHA_SOLVER_URL.rstrip('/')}/result",
                    params={"id": task_id}, timeout=20,
                ).json()
                if result.get("status") == "ready":
                    return (result.get("solution") or {}).get("token")
                if result.get("errorId"):
                    return None
                time.sleep(2)
        except Exception:
            return None
        return None

    def _handle_fc_lc(self, url: str) -> BypassResult:
        """fc-lc.xyz (fc.lc alias domain): Cloudflare managed challenge
        on every lane from this egress 2026-12-18, with a captcha form
        behind it. Registered partial; needs a browser/FlareSolverr
        session before any handler can be proven."""
        family = "fc-lc.xyz"
        session = self._fresh_session()
        try:
            page = session.get(url, timeout=self.timeout)
        except Exception as exc:
            return BypassResult(0, url, family, "REQUEST_FAILED",
                                stage="landing", blockers=[str(exc)])
        if self._is_cloudflare_challenge(page) or page.status_code == 403:
            return BypassResult(0, url, family, "CLOUDFLARE_CHALLENGE",
                                stage="landing",
                                facts={"status_code": page.status_code},
                                blockers=["Cloudflare managed challenge; needs a browser/FlareSolverr-class session, then a captcha"])
        return BypassResult(0, url, family, "FLOW_NOT_MAPPED", stage="landing",
                            facts={"status_code": page.status_code},
                            blockers=["landing reached but the captcha flow is not mapped yet"])

    def _handle_icutlink(self, url: str) -> BypassResult:
        """icutlink.com: AdlinkFly CakePHP form posting to
        tracking.eu.org/out.php, gated by a custom "select the number"
        captcha (challenge.icutlink.com/ic-challenges.js fills the
        hidden ct field). Mapped live 2026-12-18 from a VPS egress
        (local egress got Cloudflare/HTTPS resets). Registered partial:
        finishing it needs a browser lane that can read the challenge
        and click the right number, then replay the out.php chain."""
        family = "icutlink.com"
        session = self._fresh_session()
        try:
            page = session.get(url, timeout=self.timeout)
        except Exception as exc:
            return BypassResult(0, url, family, "REQUEST_FAILED",
                                stage="landing",
                                blockers=[f"HTTPS failed from this egress: {exc}"])
        if self._is_cloudflare_challenge(page) or page.status_code == 403:
            return BypassResult(0, url, family, "CLOUDFLARE_CHALLENGE",
                                stage="landing",
                                facts={"status_code": page.status_code},
                                blockers=["Cloudflare challenge on the landing page"])
        html = page.text or ""
        if "ic-challenges" in html or 'name="ct"' in html:
            return BypassResult(
                0, url, family, "CUSTOM_CAPTCHA_REQUIRED", stage="captcha",
                facts={"status_code": page.status_code,
                       "captcha_type": "icutlink-number-select"},
                blockers=["custom number-select captcha needs a browser "
                          "lane to click the challenge, then the "
                          "tracking.eu.org/out.php chain"])
        return BypassResult(0, url, family, "FLOW_NOT_MAPPED", stage="landing",
                            facts={"status_code": page.status_code},
                            blockers=["landing reached but the flow is not mapped yet"])

    def _handle_sfl(self, url: str) -> BypassResult:
        family = "sfl.gl"
        facts: dict[str, Any] = {}
        try:
            session = self._new_impersonated_session()
            facts["egress_mode"] = "direct"
            entry = session.get(url, timeout=self.timeout, allow_redirects=True)
            soup = BeautifulSoup(entry.text, "html.parser")
            facts.update(self._common_facts_for_session(entry, soup, session))
            if self._is_cloudflare_block(entry, soup):
                for proxy in self._sfl_proxy_candidates():
                    proxy_session = self._new_impersonated_session()
                    try:
                        proxy_session.proxies = proxy
                    except Exception:
                        pass
                    proxy_entry = proxy_session.get(url, timeout=self.timeout, allow_redirects=True, proxies=proxy)
                    proxy_soup = BeautifulSoup(proxy_entry.text, "html.parser")
                    if not self._is_cloudflare_block(proxy_entry, proxy_soup):
                        session = proxy_session
                        entry = proxy_entry
                        soup = proxy_soup
                        facts.clear()
                        facts["egress_mode"] = "proxy-fallback"
                        facts["proxy"] = next(iter(proxy.values())) if proxy else None
                        facts.update(self._common_facts_for_session(entry, soup, session))
                        break
                else:
                    return BypassResult(
                        status=0,
                        input_url=url,
                        family=family,
                        message="CLOUDFLARE_BLOCKED",
                        stage="entry-cloudflare",
                        facts=facts,
                        blockers=["Cloudflare access denied / IP block sebelum form SafelinkU muncul"],
                    )

            form = soup.find("form")
            if not form:
                return BypassResult(
                    status=0,
                    input_url=url,
                    family=family,
                    message="ENTRY_FORM_NOT_FOUND",
                    stage="entry",
                    facts=facts,
                    blockers=["form redirect.php tidak ditemukan di entry page"],
                )

            action = urljoin(entry.url, form.get("action") or "")
            hidden = self._extract_hidden_inputs(form)
            facts["entry_form_action"] = action
            facts["entry_hidden_inputs"] = hidden
            redirect_url = f"{action}?{urlencode(hidden)}"
            redirect_response = session.get(
                redirect_url,
                timeout=self.timeout,
                allow_redirects=False,
                headers={"Referer": entry.url},
            )
            article_url = urljoin(action, redirect_response.headers.get("location", ""))
            facts["article_redirect_status"] = redirect_response.status_code
            facts["article_url"] = article_url
            if not article_url:
                return BypassResult(
                    status=0,
                    input_url=url,
                    family=family,
                    message="ARTICLE_REDIRECT_NOT_FOUND",
                    stage="redirect",
                    facts=facts,
                    blockers=["redirect article app.khaddavi.net tidak ditemukan"],
                )

            article = session.get(article_url, timeout=self.timeout, allow_redirects=True, headers={"Referer": redirect_url})
            facts["article_final_url"] = article.url
            app_base = f"{urlparse(article.url).scheme}://{urlparse(article.url).netloc}"
            api_headers = {
                "Accept": "application/json, text/plain, */*",
                "Content-Type": "application/json",
                "Origin": app_base,
                "Referer": article.url,
            }

            session_response = session.post(f"{app_base}/api/session", json={}, headers=api_headers, timeout=self.timeout)
            session_payload = self._safe_json(session_response)
            facts["api_session"] = session_payload
            wait_seconds = 10 if int(session_payload.get("step") or 1) == 1 else 3
            facts["wait_seconds"] = wait_seconds
            time.sleep(wait_seconds)

            captcha = session_payload.get("captcha")
            if captcha:
                return BypassResult(
                    status=0,
                    input_url=url,
                    family=family,
                    message="CAPTCHA_REQUIRED",
                    stage="api-session",
                    facts=facts,
                    blockers=[f"api/session meminta captcha: {captcha}"],
                )

            verify_response = session.post(
                f"{app_base}/api/verify",
                json={"_a": True, "captcha": None, "passcode": None},
                headers={**api_headers, "Idempotency-Key": str(uuid.uuid4())},
                timeout=self.timeout,
            )
            verify_payload = self._safe_json(verify_response)
            facts["api_verify"] = verify_payload

            go_response = session.post(
                f"{app_base}/api/go",
                json={"key": hidden.get("alias"), "size": 0, "_dvc": "desktop"},
                headers={**api_headers, "Idempotency-Key": str(uuid.uuid4())},
                timeout=self.timeout,
            )
            go_payload = self._safe_json(go_response)
            facts["api_go"] = go_payload
            ready_url = go_payload.get("url")
            if not ready_url:
                return BypassResult(
                    status=0,
                    input_url=url,
                    family=family,
                    message="READY_URL_NOT_FOUND",
                    stage="api-go",
                    facts=facts,
                    blockers=["api/go belum mengembalikan ready URL"],
                )

            ready = session.get(ready_url, timeout=self.timeout, allow_redirects=True, headers={"Referer": article.url})
            facts["ready_url"] = ready.url
            target = self._extract_sfl_ready_target(ready.text)
            facts["ready_target"] = target
            if target:
                return BypassResult(
                    status=1,
                    input_url=url,
                    family=family,
                    message="SFL_API_FLOW_OK",
                    bypass_url=target,
                    stage="ready-page",
                    facts=facts,
                    notes=["target final diekstrak dari ready page setelah API session/verify/go flow"],
                )

            return BypassResult(
                status=0,
                input_url=url,
                family=family,
                message="READY_TARGET_NOT_FOUND",
                stage="ready-page",
                facts=facts,
                blockers=["ready page tidak memuat window.location.href final"],
            )
        except Exception as exc:
            return BypassResult(
                status=0,
                input_url=url,
                family=family,
                message="REQUEST_FAILED",
                facts=facts,
                blockers=[str(exc)],
            )

    def _handle_gplinks(self, url: str) -> BypassResult:
        family = "gplinks.co"
        facts: dict[str, Any] = {}
        try:
            http_fast = self._resolve_gplinks_http_fast(url) if GPLINKS_HTTP_FAST_ENABLED else {"status": 0, "stage": "http-fast-skipped", "message": "disabled by env"}
            if http_fast.get("status") == 1 and http_fast.get("bypass_url"):
                facts["live_stage"] = http_fast.get("stage")
                facts["decoded_query"] = http_fast.get("decoded_query")
                facts["sitekey"] = http_fast.get("sitekey")
                facts["token_used"] = http_fast.get("token_used")
                facts["token_source"] = http_fast.get("token_source")
                facts["waited_seconds"] = http_fast.get("waited_seconds")
                return BypassResult(
                    status=1,
                    input_url=url,
                    family=family,
                    message="GPLINKS_FINAL_OK",
                    bypass_url=self._clean_url(http_fast["bypass_url"]),
                    stage="http-fast",
                    facts=facts,
                    notes=[
                        "GPLinks returned final target through the HTTP fast helper",
                        "success is claimed only after /links/go returns a non-gplinks downstream target",
                    ],
                )
            if http_fast:
                facts["http_fast_stage"] = http_fast.get("stage")
                facts["http_fast_message"] = http_fast.get("message")
                facts["http_fast_waited_seconds"] = http_fast.get("waited_seconds")

            live = self._resolve_gplinks_live(url)
            if live.get("status") == 1 and live.get("bypass_url"):
                facts["live_stage"] = live.get("stage")
                facts["decoded_query"] = live.get("decoded_query")
                facts["sitekey"] = live.get("sitekey")
                facts["token_used"] = live.get("token_used")
                facts["waited_seconds"] = live.get("waited_seconds")
                return BypassResult(
                    status=1,
                    input_url=url,
                    family=family,
                    message="GPLINKS_FINAL_OK",
                    bypass_url=self._clean_url(live["bypass_url"]),
                    stage="live-browser",
                    facts=facts,
                    notes=[
                        "PowerGam steps completed in a browser, then the final gplinks page was unlocked via its Turnstile callback path",
                        "success is claimed only after the final page exposes a non-gplinks downstream target",
                    ],
                )
            if live:
                facts["live_stage"] = live.get("stage")
                facts["live_message"] = live.get("message")
                facts["live_final_url"] = live.get("final_url")

            session = self._new_impersonated_session()
            entry = session.get(url, timeout=self.timeout, allow_redirects=False)
            facts["entry_status"] = entry.status_code
            facts["entry_redirect"] = self._clean_url(entry.headers.get("location", "")) or None
            power_url = facts["entry_redirect"] or ""
            if not power_url:
                return BypassResult(
                    status=0,
                    input_url=url,
                    family=family,
                    message="POWERGAM_REDIRECT_NOT_FOUND",
                    stage="entry",
                    facts=facts,
                    blockers=["entry tidak memberi redirect ke powergam.online"],
                )

            decoded = self._decode_gplinks_power_query(power_url)
            facts["decoded_query"] = decoded
            lid = decoded.get("lid") or ""
            pid = decoded.get("pid") or ""
            vid = decoded.get("vid") or ""
            facts["target_final_candidate"] = f"https://gplinks.co/{lid}?pid={pid}&vid={vid}" if lid and pid and vid else None

            power = session.get(power_url, timeout=self.timeout, allow_redirects=True, headers={"Referer": url})
            soup = BeautifulSoup(power.text, "html.parser")
            facts.update(self._common_facts_for_session(power, soup, session))
            form = soup.select_one("form#adsForm") or soup.find("form")
            facts["form_action"] = urljoin(power.url, form.get("action") or "") if form else None
            facts["hidden_inputs"] = self._extract_hidden_inputs(form or soup)
            facts["has_ads_form"] = bool(form)

            return BypassResult(
                status=0,
                input_url=url,
                family=family,
                message="POWERGAM_STEPS_MAPPED",
                stage="powergam-mapped",
                facts=facts,
                blockers=[
                    "PowerGam step flow mapped, but naive 3-step replay still returns gplinks not_enough_steps",
                    "missing server-side ad impression/conversion contract before final target can be claimed",
                ],
                notes=["target_final_candidate is a JS-computed candidate, not a verified final bypass result"],
            )
        except Exception as exc:
            return BypassResult(
                status=0,
                input_url=url,
                family=family,
                message="REQUEST_FAILED",
                facts=facts,
                blockers=[str(exc)],
            )

    def _resolve_gplinks_http_fast(self, url: str) -> dict[str, Any]:
        if not (os.path.exists(GPLINKS_HTTP_FAST_HELPER) and os.path.exists(GPLINKS_HTTP_FAST_PYTHON)):
            return {}

        env = os.environ.copy()
        helper_pythonpath_parts = [part for part in [GPLINKS_HTTP_FAST_PYTHONPATH, HELPER_PYTHONPATH] if part]
        if helper_pythonpath_parts:
            existing = env.get("PYTHONPATH", "")
            helper_pythonpath = ":".join(helper_pythonpath_parts)
            env["PYTHONPATH"] = f"{helper_pythonpath}:{existing}" if existing else helper_pythonpath
        try:
            proc = subprocess.run(
                [
                    GPLINKS_HTTP_FAST_PYTHON,
                    GPLINKS_HTTP_FAST_HELPER,
                    url,
                    "--timeout",
                    str(GPLINKS_HTTP_FAST_TIMEOUT),
                    "--solver-url",
                    GPLINKS_TURNSTILE_SOLVER_URL,
                ],
                capture_output=True,
                text=True,
                timeout=GPLINKS_HTTP_FAST_TIMEOUT + 30,
                env=env,
            )
        except subprocess.TimeoutExpired:
            return {"status": 0, "message": "gplinks HTTP fast timeout", "stage": "http-fast-timeout"}
        except Exception as exc:
            return {"status": 0, "message": str(exc), "stage": "http-fast-error"}

        stdout = (proc.stdout or "").strip()
        if not stdout:
            return {"status": 0, "message": (proc.stderr or "").strip() or f"helper exit {proc.returncode}", "stage": "http-fast-no-output"}
        last_line = stdout.splitlines()[-1]
        try:
            payload = json.loads(last_line)
        except Exception:
            return {"status": 0, "message": (proc.stderr or "").strip() or f"helper output tidak valid: {last_line[:240]}", "stage": "http-fast-invalid-output"}
        if proc.returncode != 0 and not payload.get("message"):
            payload["message"] = f"helper exit {proc.returncode}"
        return payload

    def _resolve_gplinks_live(self, url: str) -> dict[str, Any]:
        if not (os.path.exists(GPLINKS_LIVE_HELPER) and os.path.exists(GPLINKS_HELPER_PYTHON)):
            return {}

        env = os.environ.copy()
        helper_pythonpath_parts = [part for part in [GPLINKS_HELPER_PYTHONPATH, HELPER_PYTHONPATH] if part]
        if helper_pythonpath_parts:
            existing = env.get("PYTHONPATH", "")
            helper_pythonpath = ":".join(helper_pythonpath_parts)
            env["PYTHONPATH"] = f"{helper_pythonpath}:{existing}" if existing else helper_pythonpath
        try:
            proc = subprocess.run(
                [
                    GPLINKS_HELPER_PYTHON,
                    GPLINKS_LIVE_HELPER,
                    url,
                    "--timeout",
                    str(GPLINKS_BROWSER_TIMEOUT),
                    "--solver-url",
                    GPLINKS_TURNSTILE_SOLVER_URL,
                ],
                capture_output=True,
                text=True,
                timeout=GPLINKS_BROWSER_TIMEOUT + 45,
                env=env,
            )
        except subprocess.TimeoutExpired:
            return {"status": 0, "message": "gplinks live browser timeout", "stage": "live-browser-timeout"}
        except Exception as exc:
            return {"status": 0, "message": str(exc), "stage": "live-browser-error"}

        stdout = (proc.stdout or "").strip()
        if not stdout:
            return {"status": 0, "message": (proc.stderr or "").strip() or f"helper exit {proc.returncode}", "stage": "live-browser-no-output"}
        last_line = stdout.splitlines()[-1]
        try:
            payload = json.loads(last_line)
        except Exception:
            return {"status": 0, "message": (proc.stderr or "").strip() or f"helper output tidak valid: {last_line[:240]}", "stage": "live-browser-invalid-output"}
        if proc.returncode != 0 and not payload.get("message"):
            payload["message"] = f"helper exit {proc.returncode}"
        return payload

    def _handle_ez4short(self, url: str) -> BypassResult:
        family = "ez4short.com"
        facts: dict[str, Any] = {"fast_referer": "https://game5s.com/"}
        try:
            session = self._new_impersonated_session()
            page = session.get(
                url,
                timeout=self.timeout,
                allow_redirects=True,
                headers={"Referer": "https://game5s.com/"},
            )
            soup = BeautifulSoup(page.text, "html.parser")
            facts.update(self._common_facts_for_session(page, soup, session))
            form = soup.select_one("form#go-link")
            if not form:
                return BypassResult(
                    status=0,
                    input_url=url,
                    family=family,
                    message="GO_LINK_FORM_NOT_FOUND",
                    stage="game5s-referer-entry",
                    facts=facts,
                    blockers=["game5s referer belum membuka form#go-link pada response ini"],
                )

            hidden = self._extract_hidden_inputs(form)
            action = urljoin(page.url, form.get("action") or "/links/go")
            timer = self._extract_numeric_timer(page.text, default=3.0)
            wait_seconds = max(timer + 0.2, 3.2)
            facts["go_link_action"] = action
            facts["hidden_inputs"] = hidden
            facts["timer_seconds"] = timer
            facts["wait_seconds"] = wait_seconds
            time.sleep(wait_seconds)

            submit = session.post(
                action,
                data=hidden,
                timeout=self.timeout,
                headers={
                    "Origin": "https://ez4short.com",
                    "Referer": page.url,
                    "X-Requested-With": "XMLHttpRequest",
                    "Accept": "application/json, text/javascript, */*; q=0.01",
                },
            )
            payload = self._safe_json(submit)
            facts["submit_payload"] = payload
            target = self._clean_url(str(payload.get("url") or "")) or None
            if payload.get("status") == "success" and target:
                return BypassResult(
                    status=1,
                    input_url=url,
                    family=family,
                    message="EZ4SHORT_FAST_CHAIN_OK",
                    bypass_url=target,
                    stage="game5s-referer-go-link",
                    facts=facts,
                    notes=["fast lane uses game5s referer to unlock fresh go-link form, then waits final timer before /links/go"],
                )

            return BypassResult(
                status=0,
                input_url=url,
                family=family,
                message="EZ4SHORT_SUBMIT_FAILED",
                stage="links-go",
                facts=facts,
                blockers=[str(payload.get("message") or "links/go did not return success URL")],
            )
        except Exception as exc:
            return BypassResult(
                status=0,
                input_url=url,
                family=family,
                message="REQUEST_FAILED",
                facts=facts,
                blockers=[str(exc)],
            )


    def _handle_cuty(self, url: str) -> BypassResult:
        family = "cuty.io"
        facts: dict[str, Any] = {
            "helper": CUTY_LIVE_HELPER,
            "http_fast_helper": CUTY_HTTP_FAST_HELPER,
            "solver_url": CUTY_TURNSTILE_SOLVER_URL,
        }
        http_fast = self._resolve_cuty_http_fast(url)
        facts.update({
            "http_fast_stage": http_fast.get("stage"),
            "http_fast_message": http_fast.get("message"),
            "http_fast_final_url": http_fast.get("final_url"),
            "http_fast_waited_seconds": http_fast.get("waited_seconds"),
            "sitekey": http_fast.get("sitekey"),
            "http_fast_timeline": http_fast.get("timeline") or [],
        })
        if http_fast.get("status") == 1 and http_fast.get("bypass_url"):
            return BypassResult(
                status=1,
                input_url=url,
                family=family,
                message="CUTY_HTTP_FAST_OK",
                bypass_url=http_fast.get("bypass_url"),
                stage=http_fast.get("stage") or "http-final",
                facts=facts,
                notes=[
                    "HTTP helper replays the cuttlinks forms, local Turnstile solver token, timer, optional VHit lifecycle calls, and final /go submit",
                    "browser helper remains the fallback if the HTTP lane does not return a downstream final URL",
                ],
            )
        if not CUTY_BROWSER_FALLBACK_ENABLED:
            return BypassResult(
                status=0,
                input_url=url,
                family=family,
                message="CUTY_HTTP_FAST_FAILED",
                stage=http_fast.get("stage") or "http-final",
                facts=facts,
                blockers=[f"browser fallback disabled; HTTP fast lane failed: {http_fast.get('message') or 'unknown error'}"],
                notes=["set SHORTLINK_BYPASS_CUTY_BROWSER_FALLBACK=1 to allow the older browser fallback"],
            )

        live = self._resolve_cuty_live(url)
        facts.update({
            "live_stage": live.get("stage"),
            "final_url": live.get("final_url"),
            "final_title": live.get("final_title"),
            "sitekey": live.get("sitekey") or facts.get("sitekey"),
            "solver_error": live.get("solver_error"),
            "waited_seconds": live.get("waited_seconds"),
            "timeline": live.get("timeline") or [],
        })
        if live.get("status") == 1 and live.get("bypass_url"):
            return BypassResult(
                status=1,
                input_url=url,
                family=family,
                message="CUTY_LIVE_TURNSTILE_CHAIN_OK",
                bypass_url=live.get("bypass_url"),
                stage=live.get("stage") or "live-browser-turnstile-go",
                facts=facts,
                notes=[
                    "HTTP fast helper did not return a downstream final URL, so the proven live browser fallback was used",
                    "success is claimed only after the browser leaves cuttlinks/cuty to the downstream target",
                ],
            )
        return BypassResult(
            status=0,
            input_url=url,
            family=family,
            message="CUTY_LIVE_CHAIN_FAILED",
            stage=live.get("stage") or "live-browser",
            facts=facts,
            blockers=[str(live.get("solver_error") or live.get("message") or "live helper did not return downstream final URL")],
        )

    def _handle_lnbz(self, url: str) -> BypassResult:
        family = "lnbz.la"
        facts: dict[str, Any] = {}
        try:
            session = self._new_impersonated_session()
            page = session.get(url, timeout=self.timeout, allow_redirects=True)
            soup = BeautifulSoup(page.text, "html.parser")
            facts.update(self._common_facts_for_session(page, soup, session))
            facts["entry_url"] = page.url

            current = page
            current_soup = soup
            steps: list[dict[str, Any]] = []
            for index in range(1, 6):
                form = current_soup.select_one("form#go_d2") or current_soup.find("form")
                if current_soup.select_one("form#go-link"):
                    break
                if not form:
                    return BypassResult(
                        status=0,
                        input_url=url,
                        family=family,
                        message="LNBZ_CHAIN_FORM_NOT_FOUND",
                        stage=f"step-{index}",
                        facts=facts,
                        blockers=["expected entry/go_d2 form before final go-link page"],
                    )
                action = urljoin(current.url, form.get("action") or "")
                hidden = self._extract_hidden_inputs(form)
                steps.append({"index": index, "url": current.url, "action": action, "field_names": sorted(hidden.keys())})
                origin = f"{urlparse(current.url).scheme}://{urlparse(current.url).netloc}"
                current = session.post(
                    action,
                    data=hidden,
                    timeout=self.timeout,
                    allow_redirects=True,
                    headers={"Origin": origin, "Referer": current.url},
                )
                current_soup = BeautifulSoup(current.text, "html.parser")

            facts["steps"] = steps
            final_form = current_soup.select_one("form#go-link")
            if not final_form:
                return BypassResult(
                    status=0,
                    input_url=url,
                    family=family,
                    message="LNBZ_GO_LINK_FORM_NOT_FOUND",
                    stage="article-chain",
                    facts=facts,
                    blockers=["article/survey chain did not reach final form#go-link"],
                )

            hidden = self._extract_hidden_inputs(final_form)
            action = urljoin(current.url, final_form.get("action") or "/links/go")
            timer = self._extract_numeric_timer(current.text, default=15.0)
            wait_seconds = max(timer + 1.0, 16.0)
            facts["go_link_action"] = action
            facts["hidden_inputs"] = hidden
            facts["timer_seconds"] = timer
            facts["wait_seconds"] = wait_seconds
            time.sleep(wait_seconds)

            submit = session.post(
                action,
                data=hidden,
                timeout=self.timeout,
                headers={
                    "Origin": "https://lnbz.la",
                    "Referer": current.url,
                    "X-Requested-With": "XMLHttpRequest",
                    "Accept": "application/json, text/javascript, */*; q=0.01",
                },
            )
            payload = self._safe_json(submit)
            facts["submit_payload"] = payload
            target = self._clean_url(str(payload.get("url") or "")) or None
            if payload.get("status") == "success" and target:
                return BypassResult(
                    status=1,
                    input_url=url,
                    family=family,
                    message="LNBZ_ARTICLE_CHAIN_OK",
                    bypass_url=target,
                    stage="links-go",
                    facts=facts,
                    notes=["same-session article chain reached form#go-link and /links/go returned the downstream URL"],
                )

            return BypassResult(
                status=0,
                input_url=url,
                family=family,
                message="LNBZ_SUBMIT_FAILED",
                stage="links-go",
                facts=facts,
                blockers=[str(payload.get("message") or "links/go did not return success URL")],
            )
        except Exception as exc:
            return BypassResult(
                status=0,
                input_url=url,
                family=family,
                message="REQUEST_FAILED",
                facts=facts,
                blockers=[str(exc)],
            )

    def _handle_shrinki_turnstile(self, url: str, family: str, soup: Any,
                                  facts: dict[str, Any],
                                  config: dict[str, Any]) -> BypassResult:
        sitekey = str(config.get("turnstile_site_key") or facts.get("sitekey") or "")
        token = self._solve_turnstile_token(url, sitekey,
                                            SHRINKI_TURNSTILE_SOLVER_URL)
        if not token:
            return BypassResult(
                0, url, family, "TURNSTILE_SOLVER_REQUIRED", stage="captcha",
                facts=facts,
                blockers=["Turnstile captcha is enforced server-side and "
                          "no local Turnstile solver answered "
                          "(SHORTLINK_BYPASS_SHRINKI_TURNSTILE_SOLVER_URL)"])
        form = soup.find("form")
        fields = self._form_fields(form)
        fields["cf-turnstile-response"] = token
        counter = config.get("counter_value")
        try:
            wait = min(float(counter), 30.0) if counter else 10.0
        except (TypeError, ValueError):
            wait = 10.0
        time.sleep(wait)
        page_url = url
        for step in range(4):
            action = urljoin(page_url, (form.get("action") if form else "") or page_url)
            try:
                page = self.session.post(
                    action, data=fields, timeout=self.timeout,
                    allow_redirects=False,
                    headers={"Referer": page_url})
            except Exception as exc:
                return BypassResult(0, url, family, "REQUEST_FAILED",
                                    stage="captcha-submit", facts=facts,
                                    blockers=[str(exc)])
            location = page.headers.get("location") or ""
            if location:
                target = urljoin(page_url, location)
                if self._off_family(target, {"shrinki.cc", "shrinkme.io"}):
                    return BypassResult(1, url, family, "SHRINKI_TURNSTILE_OK",
                                        bypass_url=self._clean_url(target),
                                        stage="captcha-submit", facts=facts)
                page_url = target
                try:
                    page = self.session.get(page_url, timeout=self.timeout,
                                            headers={"Referer": url})
                except Exception as exc:
                    return BypassResult(0, url, family, "REQUEST_FAILED",
                                        stage="after-captcha", facts=facts,
                                        blockers=[str(exc)])
            soup = BeautifulSoup(page.text or "", "html.parser")
            go_form = None
            for candidate in soup.find_all("form"):
                if "/links/go" in (candidate.get("action") or ""):
                    go_form = candidate
                    break
            if go_form is None:
                return BypassResult(
                    0, url, family, "GO_LINK_NOT_FOUND", stage="after-captcha",
                    facts=facts,
                    blockers=["captcha accepted but no /links/go form found; "
                              "chain not proven yet"])
            form = go_form
            fields = self._form_fields(form)
            time.sleep(wait)
        return BypassResult(0, url, family, "TOO_MANY_STEPS", stage="go-link",
                            facts=facts, blockers=["more than 4 form steps"])

    def _handle_shrinkme(self, url: str, family: str = "shrinkme.click") -> BypassResult:
        try:
            response = self._get(url)
        except Exception as exc:
            return BypassResult(
                status=0,
                input_url=url,
                family=family,
                message="REQUEST_FAILED",
                blockers=[str(exc)],
            )

        soup = BeautifulSoup(response.text, "html.parser")
        facts = self._common_facts(response, soup)
        config = self._extract_runtime_config(response.text)
        facts.update(config)
        hidden = self._extract_hidden_inputs(soup)
        facts["hidden_inputs"] = hidden

        embedded_urls = self._collect_embedded_urls(response.text, hidden)
        continue_hint = self._extract_shrinkme_continue_hint(response.text, url)
        if continue_hint and continue_hint not in embedded_urls:
            embedded_urls.append(continue_hint)
        facts["embedded_urls"] = embedded_urls
        facts["continue_hint"] = continue_hint

        # shrinki.cc (ShrinkMe.io) landing is a Turnstile captcha page,
        # proven live from a VPS egress 2026-12-18: POST without a
        # cf-turnstile-response loops back to the same page, so the
        # captcha is enforced server-side. With a local Turnstile
        # solver configured, replay the captcha form and the go-link
        # chain; without one, name the blocker instead of guessing.
        if family == "shrinki.cc" and config.get("captcha_type") == "turnstile":
            return self._handle_shrinki_turnstile(url, family, soup, facts, config)

        direct_mrproblogger = self._resolve_shrinkme_direct_mrproblogger(url)
        if direct_mrproblogger:
            facts["mrproblogger_direct"] = direct_mrproblogger
            if direct_mrproblogger.get("bypass_url"):
                return BypassResult(
                    status=1,
                    input_url=url,
                    family=family,
                    message="MRPROBLOGGER_DIRECT_CHAIN_OK",
                    bypass_url=direct_mrproblogger.get("bypass_url"),
                    stage="mrproblogger-direct",
                    facts=facts,
                    notes=[
                        "shortcut cepat: alias shrinkme langsung dibuka ke MrProBlogger dengan referer ThemeZon, tanpa replay penuh ThemeZon article chain",
                        f"timer mrproblogger ditunggu {direct_mrproblogger.get('waited_seconds', 0)} detik sebelum submit final form",
                    ],
                )

        themezon = self._resolve_shrinkme_themezon(url, continue_hint)
        if themezon:
            facts["themezon"] = themezon
            article_url = themezon.get("article_url")
            if article_url and article_url not in embedded_urls:
                embedded_urls.append(article_url)
                facts["embedded_urls"] = embedded_urls
            mrproblogger = self._resolve_shrinkme_mrproblogger(
                input_url=url,
                continue_hint=continue_hint,
                article_url=article_url,
            )
            if mrproblogger:
                facts["mrproblogger"] = mrproblogger
                if mrproblogger.get("bypass_url"):
                    return BypassResult(
                        status=1,
                        input_url=url,
                        family=family,
                        message="THEMEZON_MRPROBLOGGER_CHAIN_OK",
                        bypass_url=mrproblogger.get("bypass_url"),
                        stage="themezon-mrproblogger",
                        facts=facts,
                        notes=[
                            "shrinkme direplay lewat continue hint ThemeZon lalu final form /links/go di MrProBlogger",
                            f"timer mrproblogger ditunggu {mrproblogger.get('waited_seconds', 0)} detik sebelum submit final form",
                        ],
                    )
            if article_url:
                blockers = [
                    "hasil yang ditemukan baru article/interstitial ThemeZon, belum downstream reward URL final",
                ]
                if mrproblogger and mrproblogger.get("message"):
                    blockers.append(f"mrproblogger lane belum selesai: {mrproblogger['message']}")
                return BypassResult(
                    status=0,
                    input_url=url,
                    family=family,
                    message="THEMEZON_ARTICLE_EXTRACTED",
                    bypass_url=article_url,
                    stage="themezon-hop",
                    facts=facts,
                    blockers=blockers,
                    notes=[
                        "themezon hop berhasil direplay via HTTP dengan referer shrinkme yang benar",
                        "bypass_url disimpan sebagai petunjuk intermediate, jangan diperlakukan sebagai hasil bypass final",
                    ],
                )

        if continue_hint:
            return BypassResult(
                status=0,
                input_url=url,
                family=family,
                message="ENTRY_MAPPED_CONTINUE_HINT_FOUND",
                stage="captcha-gated",
                facts=facts,
                blockers=[
                    "themezon hop belum berhasil direplay penuh",
                    "hasil final downstream reward URL masih belum terbukti",
                ],
                notes=["continue hint sudah kelihatan, tapi itu belum final downstream reward URL"],
            )

        return BypassResult(
            status=0,
            input_url=url,
            family=family,
            message="CAPTCHA_FLOW_NOT_YET_REPLAYED",
            stage="entry-mapped",
            facts=facts,
            blockers=[
                "reCAPTCHA flow belum diselesaikan",
                "continue URL belum bisa dipastikan dari HTML statis saja",
            ],
        )

    def _handle_shortano_family(self, url: str) -> BypassResult:
        host = urlparse(url).netloc.lower()
        family = "shortino.link" if host == "shortino.link" or host.endswith(".shortino.link") else "shortano.link"
        try:
            response = self._get(url)
        except Exception as exc:
            return BypassResult(
                status=0,
                input_url=url,
                family=family,
                message="REQUEST_FAILED",
                stage="entry",
                blockers=[str(exc)],
            )

        soup = BeautifulSoup(response.text, "html.parser")
        facts = self._common_facts(response, soup)
        facts.update(self._extract_runtime_config(response.text))
        hidden = self._extract_hidden_inputs(soup)
        facts["hidden_inputs"] = hidden
        facts["embedded_urls"] = self._collect_embedded_urls(response.text, hidden)
        facts["forms"] = [str(form)[:500] for form in soup.find_all("form")[:5]]

        if self._is_cloudflare_block(response, soup):
            return BypassResult(
                status=0,
                input_url=url,
                family=family,
                message="CLOUDFLARE_BLOCKED",
                stage="entry-cloudflare",
                facts=facts,
                blockers=[
                    "entry page is behind Cloudflare from this VPS/runtime",
                    "need a reusable clearance/helper lane before the downstream timer/form can be mapped",
                ],
                notes=[
                    "ClaimCoin live probe reached this host from /links/go, so the family is registered as partial rather than unknown",
                    "do not treat this as a reward-capable bypass until ClaimCoin /links/back callback mutates the authenticated wall",
                ],
            )

        final_candidate = self._select_final_url(facts["embedded_urls"], url)
        if final_candidate and "/links/back/" in final_candidate:
            return BypassResult(
                status=1,
                input_url=url,
                family=family,
                message="CLAIMCOIN_CALLBACK_EXTRACTED",
                bypass_url=final_candidate,
                stage="entry-static-callback",
                facts=facts,
                notes=["static page exposed a ClaimCoin callback candidate; caller must still verify authenticated reward mutation"],
            )

        return BypassResult(
            status=0,
            input_url=url,
            family=family,
            message="ENTRY_MAPPED_NO_FINAL_CALLBACK",
            stage="entry-mapped",
            facts=facts,
            blockers=["no ClaimCoin /links/back callback found in mapped page yet"],
        )

    def _handle_adlink_click(self, url: str) -> BypassResult:
        try:
            response = self._get(url)
        except Exception as exc:
            return BypassResult(
                status=0,
                input_url=url,
                family="link.adlink.click",
                message="REQUEST_FAILED",
                blockers=[str(exc)],
            )

        soup = BeautifulSoup(response.text, "html.parser")
        facts = self._common_facts(response, soup)
        config = self._extract_runtime_config(response.text)
        facts.update(config)
        hidden = self._extract_hidden_inputs(soup)
        facts["hidden_inputs"] = hidden
        embedded_urls = self._collect_embedded_urls(response.text, hidden)
        preferred = self._pick_preferred_bypass_url(embedded_urls, input_url=url)
        facts["embedded_urls"] = embedded_urls

        if self._is_cloudflare_challenge(response):
            facts["cloudflare"] = True
            facts["challenge_type"] = "managed"
            facts["cf_ray"] = response.headers.get("cf-ray")
            facts["cf_mitigated"] = response.headers.get("cf-mitigated")

            http_fast = self._resolve_adlink_http(url)
            facts["http_impersonation"] = http_fast
            if http_fast.get("status") == 1 and http_fast.get("bypass_url"):
                notes = [
                    "hasil ini diambil tanpa Selenium, lewat HTTP TLS impersonation langsung ke blog.adlink.click",
                    "plain requests tetap kena Cloudflare, jadi lane cepat ini bergantung pada fingerprint client yang lebih mirip browser asli",
                ]
                return BypassResult(
                    status=1,
                    input_url=url,
                    family="link.adlink.click",
                    message="HTTP_IMPERSONATION_BYPASS_OK",
                    bypass_url=http_fast.get("bypass_url"),
                    stage=http_fast.get("stage") or "blog-http-fast",
                    facts=facts,
                    notes=notes,
                )

            live = self._resolve_adlink_live(url)
            facts["live_runner"] = "undetected-chromedriver-xvfb"
            facts["live_title"] = live.get("final_title")
            facts["live_cookie_names"] = live.get("cookie_names") or []
            facts["secure_url"] = live.get("secure_url")
            facts["cf_clearance_seen"] = bool(live.get("cf_clearance_seen"))
            facts["timeline"] = live.get("timeline") or []
            facts["live_stage"] = live.get("stage")
            facts["live_external_url"] = live.get("external_url")
            facts["blog_form_action"] = live.get("blog_form_action")
            facts["blog_ad_form_data_present"] = live.get("blog_ad_form_data_present")
            facts["target_text"] = live.get("target_text")
            facts["maqal360_steps"] = live.get("maqal360_steps") or []

            if live.get("status") == 1 and live.get("bypass_url"):
                notes = [
                    "hasil ini diambil dari browser live non-headless untuk menembus Cloudflare managed challenge",
                ]
                if (live.get("stage") or "") == "blog-fast-final":
                    notes.append("setelah Cloudflare clear, helper langsung lompat ke page blog.adlink.click dan ekstrak target final di sana")
                else:
                    notes.append("flow lanjut melewati rantai maqal360 lalu mengekstrak target akhir dari page blog.adlink.click")
                return BypassResult(
                    status=1,
                    input_url=url,
                    family="link.adlink.click",
                    message="LIVE_BROWSER_CHAIN_BYPASS_OK",
                    bypass_url=live.get("bypass_url"),
                    stage=live.get("stage") or "live-browser",
                    facts=facts,
                    notes=notes,
                )

            if live.get("status") == 1 and live.get("final_url"):
                return BypassResult(
                    status=0,
                    input_url=url,
                    family="link.adlink.click",
                    message="LIVE_BROWSER_INTERMEDIATE_ONLY",
                    bypass_url=None,
                    stage=live.get("stage") or "live-browser",
                    facts=facts,
                    blockers=[
                        "browser live sudah keluar dari host adlink.click, tapi target akhir belum berhasil diekstrak",
                    ],
                    notes=[
                        "hasil live browser ini masih intermediate, jadi belum dinaikkan sebagai bypass final",
                    ],
                )

            blockers = [
                "origin shortlink flow masih ketutup Cloudflare managed challenge atau chain live belum selesai",
                "butuh browser session yang bisa dapet cf_clearance lalu menyelesaikan rantai maqal360 sampai target akhir",
            ]
            if live.get("message"):
                blockers.append(f"live browser lane gagal: {live['message']}")
            return BypassResult(
                status=0,
                input_url=url,
                family="link.adlink.click",
                message="CLOUDFLARE_CHALLENGE",
                stage="cf-gate",
                facts=facts,
                blockers=blockers,
                notes=["belum ada redirect site-specific yang terverifikasi sebelum Cloudflare clear"],
            )

        if preferred:
            return BypassResult(
                status=1,
                input_url=url,
                family="link.adlink.click",
                message="EMBEDDED_TARGET_EXTRACTED",
                bypass_url=preferred,
                stage="embedded-target",
                facts=facts,
                notes=["hasil ini masih perlu dicross-check dengan flow timer/captcha live"],
            )

        return BypassResult(
            status=0,
            input_url=url,
            family="link.adlink.click",
            message="MAPPING_PENDING",
            stage="entry-mapped",
            facts=facts,
            blockers=[
                "family ini masih butuh pemetaan live yang lebih dalam",
                "belum ada verify/back URL yang bisa diangkat dengan yakin dari entry HTML saja",
            ],
        )

    def _resolve_adlink_live(self, url: str) -> dict[str, Any]:
        if not (os.path.exists(ADLINK_LIVE_HELPER) and os.path.exists(HELPER_PYTHON)):
            return {"status": 0, "message": "helper live browser tidak tersedia"}

        env = os.environ.copy()
        if HELPER_PYTHONPATH:
            existing = env.get("PYTHONPATH", "")
            env["PYTHONPATH"] = f"{HELPER_PYTHONPATH}:{existing}" if existing else HELPER_PYTHONPATH
        try:
            proc = subprocess.run(
                [
                    "xvfb-run",
                    "-a",
                    HELPER_PYTHON,
                    ADLINK_LIVE_HELPER,
                    url,
                    "--timeout",
                    str(ADLINK_BROWSER_TIMEOUT),
                ],
                capture_output=True,
                text=True,
                timeout=ADLINK_BROWSER_TIMEOUT + 30,
                env=env,
            )
        except subprocess.TimeoutExpired:
            return {"status": 0, "message": "live browser timeout"}
        except Exception as exc:
            return {"status": 0, "message": str(exc)}

        stdout = (proc.stdout or "").strip()
        if not stdout:
            stderr = (proc.stderr or "").strip()
            return {"status": 0, "message": stderr or f"helper exit {proc.returncode}"}

        last_line = stdout.splitlines()[-1]
        try:
            payload = json.loads(last_line)
        except Exception:
            stderr = (proc.stderr or "").strip()
            return {
                "status": 0,
                "message": stderr or f"helper output tidak valid: {last_line[:240]}",
            }

        if proc.returncode != 0 and not payload.get("message"):
            payload["message"] = f"helper exit {proc.returncode}"
        return payload


    def _resolve_exe_live(self, url: str) -> dict[str, Any]:
        if not (os.path.exists(EXE_LIVE_HELPER) and os.path.exists(EXE_HELPER_PYTHON)):
            return {}

        env = os.environ.copy()
        helper_pythonpath_parts = [part for part in [EXE_HELPER_PYTHONPATH, HELPER_PYTHONPATH] if part]
        if helper_pythonpath_parts:
            existing = env.get("PYTHONPATH", "")
            helper_pythonpath = ":".join(helper_pythonpath_parts)
            env["PYTHONPATH"] = f"{helper_pythonpath}:{existing}" if existing else helper_pythonpath
        try:
            proc = subprocess.run(
                [
                    EXE_HELPER_PYTHON,
                    EXE_LIVE_HELPER,
                    url,
                    "--timeout",
                    str(EXE_BROWSER_TIMEOUT),
                    "--solver-url",
                    EXE_TURNSTILE_SOLVER_URL,
                ],
                capture_output=True,
                text=True,
                timeout=EXE_BROWSER_TIMEOUT + 30,
                env=env,
            )
        except subprocess.TimeoutExpired:
            return {"status": 0, "message": "exe live browser timeout", "stage": "live-browser-timeout"}
        except Exception as exc:
            return {"status": 0, "message": str(exc), "stage": "live-browser-error"}

        stdout = (proc.stdout or "").strip()
        if not stdout:
            return {"status": 0, "message": (proc.stderr or "").strip() or f"helper exit {proc.returncode}", "stage": "live-browser-no-output"}
        last_line = stdout.splitlines()[-1]
        try:
            payload = json.loads(last_line)
        except Exception:
            return {"status": 0, "message": (proc.stderr or "").strip() or f"helper output tidak valid: {last_line[:240]}", "stage": "live-browser-invalid-output"}
        if proc.returncode != 0 and not payload.get("message"):
            payload["message"] = f"helper exit {proc.returncode}"
        return payload

    def _resolve_cuty_http_fast(self, url: str) -> dict[str, Any]:
        if not (os.path.exists(CUTY_HTTP_FAST_HELPER) and os.path.exists(CUTY_HTTP_FAST_PYTHON)):
            return {"status": 0, "message": "cuty HTTP fast helper tidak tersedia", "stage": "http-fast-unavailable"}

        env = os.environ.copy()
        helper_pythonpath_parts = [part for part in [CUTY_HTTP_FAST_PYTHONPATH, HELPER_PYTHONPATH] if part]
        if helper_pythonpath_parts:
            existing = env.get("PYTHONPATH", "")
            helper_pythonpath = ":".join(helper_pythonpath_parts)
            env["PYTHONPATH"] = f"{helper_pythonpath}:{existing}" if existing else helper_pythonpath
        try:
            proc = subprocess.run(
                [
                    CUTY_HTTP_FAST_PYTHON,
                    CUTY_HTTP_FAST_HELPER,
                    url,
                    "--timeout",
                    str(CUTY_HTTP_FAST_TIMEOUT),
                    "--solver-url",
                    CUTY_TURNSTILE_SOLVER_URL,
                ],
                capture_output=True,
                text=True,
                timeout=CUTY_HTTP_FAST_TIMEOUT + 30,
                env=env,
            )
        except subprocess.TimeoutExpired:
            return {"status": 0, "message": "cuty HTTP fast timeout", "stage": "http-fast-timeout"}
        except Exception as exc:
            return {"status": 0, "message": str(exc), "stage": "http-fast-exception"}

        stdout = (proc.stdout or "").strip()
        if not stdout:
            return {"status": 0, "message": (proc.stderr or "").strip() or f"helper exit {proc.returncode}", "stage": "http-fast-no-output"}
        last_line = stdout.splitlines()[-1]
        try:
            payload = json.loads(last_line)
        except Exception:
            return {"status": 0, "message": (proc.stderr or "").strip() or f"helper output tidak valid: {last_line[:240]}", "stage": "http-fast-invalid-output"}
        if proc.returncode != 0 and not payload.get("message"):
            payload["message"] = f"helper exit {proc.returncode}"
        return payload

    def _resolve_cuty_live(self, url: str) -> dict[str, Any]:
        if not (os.path.exists(CUTY_LIVE_HELPER) and os.path.exists(CUTY_HELPER_PYTHON)):
            return {"status": 0, "message": "cuty live helper tidak tersedia"}

        env = os.environ.copy()
        helper_pythonpath_parts = [part for part in [CUTY_HELPER_PYTHONPATH, HELPER_PYTHONPATH] if part]
        if helper_pythonpath_parts:
            existing = env.get("PYTHONPATH", "")
            helper_pythonpath = ":".join(helper_pythonpath_parts)
            env["PYTHONPATH"] = f"{helper_pythonpath}:{existing}" if existing else helper_pythonpath
        try:
            proc = subprocess.run(
                [
                    CUTY_HELPER_PYTHON,
                    CUTY_LIVE_HELPER,
                    url,
                    "--timeout",
                    str(CUTY_BROWSER_TIMEOUT),
                    "--solver-url",
                    CUTY_TURNSTILE_SOLVER_URL,
                ],
                capture_output=True,
                text=True,
                timeout=CUTY_BROWSER_TIMEOUT + 30,
                env=env,
            )
        except subprocess.TimeoutExpired:
            return {"status": 0, "message": "cuty live browser timeout"}
        except Exception as exc:
            return {"status": 0, "message": str(exc)}

        stdout = (proc.stdout or "").strip()
        if not stdout:
            return {"status": 0, "message": (proc.stderr or "").strip() or f"helper exit {proc.returncode}"}
        last_line = stdout.splitlines()[-1]
        try:
            payload = json.loads(last_line)
        except Exception:
            return {"status": 0, "message": (proc.stderr or "").strip() or f"helper output tidak valid: {last_line[:240]}"}
        if proc.returncode != 0 and not payload.get("message"):
            payload["message"] = f"helper exit {proc.returncode}"
        return payload

    def _resolve_xut_live(self, url: str) -> dict[str, Any]:
        if not (os.path.exists(XUT_LIVE_HELPER) and os.path.exists(XUT_HELPER_PYTHON)):
            return {}

        env = os.environ.copy()
        helper_pythonpath_parts = [part for part in [XUT_HELPER_PYTHONPATH, HELPER_PYTHONPATH] if part]
        if helper_pythonpath_parts:
            existing = env.get("PYTHONPATH", "")
            helper_pythonpath = ":".join(helper_pythonpath_parts)
            env["PYTHONPATH"] = f"{helper_pythonpath}:{existing}" if existing else helper_pythonpath

        helper_cmd = [
            XUT_HELPER_PYTHON,
            XUT_LIVE_HELPER,
            url,
            "--timeout",
            str(XUT_BROWSER_TIMEOUT),
        ]
        xvfb_run = "/usr/bin/xvfb-run"
        if env.get("SHORTLINK_BYPASS_XUT_HEADLESS", "0").strip().lower() not in {"1", "true", "yes"} and os.path.exists(xvfb_run):
            helper_cmd = [xvfb_run, "-a", *helper_cmd]

        attempts: list[dict[str, Any]] = []
        max_attempts = max(1, XUT_LIVE_ATTEMPTS)
        for attempt_idx in range(1, max_attempts + 1):
            try:
                proc = subprocess.run(
                    helper_cmd,
                    capture_output=True,
                    text=True,
                    timeout=XUT_BROWSER_TIMEOUT + 60,
                    env=env,
                )
            except subprocess.TimeoutExpired:
                attempts.append({"idx": attempt_idx, "status": 0, "message": "XUT_LIVE_BROWSER_TIMEOUT", "stage": "live-browser-timeout"})
                continue
            except Exception as exc:
                attempts.append({"idx": attempt_idx, "status": 0, "message": f"XUT_LIVE_BROWSER_ERROR: {exc}", "stage": "live-browser-error"})
                continue

            stdout = (proc.stdout or "").strip()
            if not stdout:
                stderr = (proc.stderr or "").strip()
                attempts.append({
                    "idx": attempt_idx,
                    "status": 0,
                    "message": stderr or f"helper exit {proc.returncode}",
                    "stage": "live-browser-no-output",
                })
                continue

            last_line = stdout.splitlines()[-1]
            try:
                payload = json.loads(last_line)
            except Exception:
                stderr = (proc.stderr or "").strip()
                attempts.append({
                    "idx": attempt_idx,
                    "status": 0,
                    "message": stderr or f"helper output tidak valid: {last_line[:240]}",
                    "stage": "live-browser-invalid-output",
                })
                continue

            if proc.returncode != 0 and not payload.get("message"):
                payload["message"] = f"helper exit {proc.returncode}"
            payload["attempt_idx"] = attempt_idx
            if payload.get("status") == 1:
                if attempts:
                    payload.setdefault("facts", {})["previous_live_attempts"] = attempts
                return payload
            attempts.append({
                "idx": attempt_idx,
                "status": payload.get("status"),
                "message": payload.get("message"),
                "stage": payload.get("stage"),
            })

        last = attempts[-1] if attempts else {"status": 0, "message": "XUT_LIVE_BROWSER_NO_ATTEMPTS", "stage": "live-browser-error"}
        return {
            "status": 0,
            "message": last.get("message") or "XUT_LIVE_BROWSER_FAILED",
            "stage": last.get("stage") or "live-browser-error",
            "facts": {"live_attempts": attempts},
            "blockers": ["helper live browser gagal mencapai final oracle setelah retry"],
        }

    def _resolve_adlink_http(self, url: str) -> dict[str, Any]:
        alias = urlparse(url).path.strip("/")
        if not alias:
            return {"status": 0, "message": "alias adlink kosong"}
        if curl_requests is None:
            return {"status": 0, "message": "curl_cffi tidak tersedia"}

        blog_url = f"https://blog.adlink.click/{alias}"
        result: dict[str, Any] = {
            "status": 0,
            "alias": alias,
            "blog_url": blog_url,
            "session_type": "curl_cffi",
            "impersonate": ADLINK_HTTP_IMPERSONATE,
        }
        session = curl_requests.Session(impersonate=ADLINK_HTTP_IMPERSONATE)
        session.headers.update(DEFAULT_HEADERS)

        def fetch_blog() -> requests.Response:
            return session.get(
                blog_url,
                headers={"Referer": "https://www.maqal360.com/"},
                timeout=self.timeout,
                allow_redirects=True,
            )

        try:
            response = fetch_blog()
        except Exception as exc:
            result["message"] = f"direct blog fetch gagal: {exc}"
            return result

        result["blog_status"] = response.status_code
        result["blog_final_url"] = response.url
        result["cookie_names"] = sorted(session.cookies.keys())

        if response.status_code >= 400 and "just a moment" in response.text.lower():
            try:
                entry = session.get(url, timeout=self.timeout, allow_redirects=True)
                result["entry_status"] = entry.status_code
                result["entry_final_url"] = entry.url
            except Exception as exc:
                result["entry_message"] = str(exc)
            try:
                response = fetch_blog()
                result["blog_retry_status"] = response.status_code
                result["blog_retry_final_url"] = response.url
                result["cookie_names"] = sorted(session.cookies.keys())
            except Exception as exc:
                result["message"] = f"blog retry gagal: {exc}"
                return result

        soup = BeautifulSoup(response.text, "html.parser")
        runtime = self._extract_runtime_config(response.text)
        result["runtime"] = runtime
        result["title"] = soup.title.get_text(strip=True) if soup.title else ""
        form = soup.select_one("form#go-link")
        target = soup.select_one("a.get-link")
        result["target_text"] = target.get_text(" ", strip=True) if target else None
        if not form:
            result["message"] = "form blog adlink tidak ditemukan"
            return result

        hidden = self._extract_hidden_inputs(form)
        action = urljoin(response.url, form.get("action") or "/links/go")
        result["form_action"] = action
        result["hidden_names"] = sorted(hidden)
        result["ad_form_data_present"] = bool(hidden.get("ad_form_data"))

        try:
            counter_value = float(runtime.get("counter_value") or 5)
        except Exception:
            counter_value = 5.0

        first_wait_seconds = max(1.0, counter_value - 1.0)
        retry_interval_seconds = 0.5
        retry_deadline = time.time() + first_wait_seconds + 2.0
        result["submit_attempts"] = []
        time.sleep(first_wait_seconds)

        submit = None
        payload: dict[str, Any] | None = None
        while time.time() <= retry_deadline:
            waited_seconds = round(first_wait_seconds + max(0.0, time.time() - (retry_deadline - 2.0)), 2)
            try:
                submit = session.post(
                    action,
                    data=hidden,
                    headers={
                        "Referer": blog_url,
                        "Origin": "https://blog.adlink.click",
                        "X-Requested-With": "XMLHttpRequest",
                        "Accept": "application/json, text/javascript, */*; q=0.01",
                    },
                    timeout=self.timeout,
                    allow_redirects=True,
                )
            except Exception as exc:
                result["message"] = f"submit blog adlink gagal: {exc}"
                return result

            try:
                payload = submit.json()
            except Exception:
                payload = {"raw": submit.text[:400]}

            final_url = self._clean_url(str(payload.get("url") or "")) if isinstance(payload, dict) else None
            attempt_row = {
                "waited_seconds": waited_seconds,
                "status_code": submit.status_code,
                "payload_status": payload.get("status") if isinstance(payload, dict) else None,
                "payload_message": payload.get("message") if isinstance(payload, dict) else None,
                "payload_url": final_url,
            }
            result["submit_attempts"].append(attempt_row)
            if final_url:
                result["status"] = 1
                result["stage"] = "blog-http-fast"
                result["waited_seconds"] = waited_seconds
                result["submit_status"] = submit.status_code
                result["submit_payload"] = payload
                result["bypass_url"] = final_url
                result["message"] = str(payload.get("message") or "OK")
                return result
            if time.time() + retry_interval_seconds > retry_deadline:
                break
            time.sleep(retry_interval_seconds)

        result["waited_seconds"] = result["submit_attempts"][-1]["waited_seconds"] if result["submit_attempts"] else first_wait_seconds
        result["submit_status"] = submit.status_code if submit is not None else None
        result["submit_payload"] = payload or {}
        result["message"] = str(payload.get("message") or "blog adlink submit tidak mengembalikan url final") if isinstance(payload, dict) else "blog adlink submit tidak valid"
        return result

    def _extract_runtime_config(self, html: str) -> dict[str, Any]:
        facts: dict[str, Any] = {}
        patterns = {
            "captcha_type": r"[\"']?captcha_type[\"']?\s*[:=]\s*[\"']([^\"']+)",
            "counter_value": r"[\"']?counter_value[\"']?\s*[:=]\s*[\"']?(\d+)",
            "counter_start": r"[\"']?counter_start[\"']?\s*[:=]\s*[\"']([^\"']+)",
            "step": r"[\"']?step[\"']?\s*[:=]\s*[\"']?(\d+)",
            "countdown": r"[\"']?countdown[\"']?\s*[:=]\s*[\"']?(\d+)",
            "captchaProvider": r"[\"']?captchaProvider[\"']?\s*[:=]\s*[\"']([^\"']+)",
            "iconcaptchaEndpoint": r"[\"']?iconcaptchaEndpoint[\"']?\s*[:=]\s*[\"']([^\"']+)",
            "verifyUrl": r"[\"']?verifyUrl[\"']?\s*[:=]\s*[\"']([^\"']+)",
            "captcha_shortlink": r"[\"']?captcha_shortlink[\"']?\s*[:=]\s*[\"']([^\"']+)",
            "targetClickCount": r"[\"']?targetClickCount[\"']?\s*[:=]\s*(\d+)",
            "turnstile_site_key": r"[\"']?turnstile_site_key[\"']?\s*[:=]\s*[\"']([^\"']+)",
            "reCAPTCHA_site_key": r"[\"']?reCAPTCHA_site_key[\"']?\s*[:=]\s*[\"']([^\"']+)",
            "hcaptcha_checkbox_site_key": r"[\"']?hcaptcha_checkbox_site_key[\"']?\s*[:=]\s*[\"']([^\"']+)",
        }
        for key, pattern in patterns.items():
            match = re.search(pattern, html, re.IGNORECASE)
            if match:
                facts[key] = match.group(1)

        dom_sitekeys = re.findall(r"data-sitekey=[\"']([^\"']+)", html, re.IGNORECASE)
        sitekeys = []
        sitekeys.extend(dom_sitekeys)
        sitekeys.extend(re.findall(r"sitekey[\"']?\s*[:=]\s*[\"']([^\"']+)", html, re.IGNORECASE))
        for key in ("turnstile_site_key", "reCAPTCHA_site_key", "hcaptcha_checkbox_site_key"):
            value = facts.get(key)
            if value:
                sitekeys.append(str(value))
        sitekeys = [
            value
            for value in dict.fromkeys(sitekeys)
            if value and not str(value).startswith("YOUR_")
        ]
        if sitekeys:
            facts["sitekeys"] = sitekeys
            if facts.get("captcha_type") == "turnstile" and facts.get("turnstile_site_key"):
                facts["sitekey"] = facts["turnstile_site_key"]
            elif facts.get("captcha_type") == "recaptcha" and dom_sitekeys:
                facts["sitekey"] = dom_sitekeys[0]
            elif facts.get("captcha_type") == "recaptcha" and facts.get("reCAPTCHA_site_key"):
                facts["sitekey"] = facts["reCAPTCHA_site_key"]
            else:
                facts["sitekey"] = sitekeys[0]
        if dom_sitekeys:
            facts["dom_sitekeys"] = list(dict.fromkeys(dom_sitekeys))
        return facts

    def _extract_hidden_inputs(self, root: Any) -> dict[str, str]:
        data: dict[str, str] = {}
        try:
            inputs = root.find_all("input")
        except Exception:
            inputs = []
        for element in inputs:
            name = (element.get("name") or "").strip()
            if not name:
                continue
            value = element.get("value") or ""
            data[name] = value
        return data

    def _collect_embedded_urls(self, html: str, hidden: dict[str, str]) -> list[str]:
        found: list[str] = []
        for candidate in URL_RE.findall(html):
            found.append(self._clean_url(candidate))
        for value in hidden.values():
            found.extend(self._decode_urls_from_blob(value))
        deduped = []
        seen = set()
        for item in found:
            cleaned = self._clean_url(item)
            if not cleaned or cleaned in seen:
                continue
            seen.add(cleaned)
            deduped.append(cleaned)
        return deduped

    def _decode_urls_from_blob(self, raw: str) -> list[str]:
        values = [raw, unquote(raw), unescape(raw)]
        found: list[str] = []
        for value in list(values):
            found.extend(URL_RE.findall(value))
            compact = re.sub(r"[^A-Za-z0-9_\-=/+]", "", value)
            if len(compact) >= 16:
                for candidate in {compact, compact + "=", compact + "=="}:
                    for decoder in (base64.b64decode, base64.urlsafe_b64decode):
                        try:
                            decoded = decoder(candidate)
                        except Exception:
                            continue
                        text = decoded.decode("utf-8", errors="ignore")
                        if text and text not in values:
                            values.append(text)
                            found.extend(URL_RE.findall(text))
        return [self._clean_url(item) for item in found if item]

    def _extract_oii_token_target(self, token: str) -> str | None:
        candidates = self._decode_urls_from_blob(token)
        for match in re.finditer(r"aHR0[A-Za-z0-9+/=]{20,}", token):
            blob = match.group(0)
            for end in range(len(blob), 19, -1):
                fragment = blob[:end]
                for padded in {fragment, fragment + "=", fragment + "=="}:
                    try:
                        text = base64.b64decode(padded).decode("utf-8", errors="ignore")
                    except Exception:
                        continue
                    candidates.extend(URL_RE.findall(text))
        for candidate in candidates:
            cleaned = self._clean_token_target_url(candidate)
            if cleaned and any(marker in cleaned for marker in [
                "/links/back/",
                "/member/shortlinks/verify/",
                "/shortlink.php?",
                "/shortlink/result/",
                "cutw.in/st?",
            ]):
                return cleaned
        return None

    def _clean_token_target_url(self, value: str) -> str | None:
        cleaned = self._clean_url(value)
        if not cleaned:
            return None
        bitcotasks_result = re.search(
            r"https?://bitcotasks\.com//shortlink/result/[A-Za-z0-9_.-]+/\d+/\d+",
            cleaned,
        )
        if bitcotasks_result:
            return bitcotasks_result.group(0)
        return cleaned

    def _extract_sfl_ready_target(self, html: str) -> str | None:
        patterns = [
            r"window\.location\.href\s*=\s*['\"]([^'\"]+)['\"]",
            r"location\.href\s*=\s*['\"]([^'\"]+)['\"]",
        ]
        for pattern in patterns:
            match = re.search(pattern, html, re.IGNORECASE)
            if not match:
                continue
            value = match.group(1).replace("\\/", "/")
            if value.startswith("http://") or value.startswith("https://"):
                return self._clean_url(value)
        return None

    def _safe_json(self, response: Any) -> dict[str, Any]:
        try:
            payload = response.json()
        except Exception:
            return {}
        return payload if isinstance(payload, dict) else {}

    def _decode_gplinks_power_query(self, url: str) -> dict[str, str | None]:
        query = parse_qs(urlparse(url).query)
        return {
            "lid": self._base64_url_decode_first(query.get("lid", [None])[0]),
            "pid": self._base64_url_decode_first(query.get("pid", [None])[0]),
            "pages": self._base64_url_decode_first(query.get("pages", [None])[0]),
            "vid": query.get("vid", [None])[0],
        }

    def _base64_url_decode_first(self, value: str | None) -> str | None:
        if not value:
            return None
        normalized = value.replace("-", "+").replace("_", "/")
        normalized += "=" * ((4 - len(normalized) % 4) % 4)
        try:
            return base64.b64decode(normalized).decode("utf-8", errors="ignore")
        except Exception:
            return None

    def _extract_numeric_timer(self, html: str, default: float) -> float:
        patterns = [
            r'id=["\']timer["\'][^>]*>\s*(\d+(?:\.\d+)?)',
            r'class=["\'][^"\']*timer[^"\']*["\'][^>]*>\s*(\d+(?:\.\d+)?)',
            r'count\d*\s*=\s*(\d+(?:\.\d+)?)',
        ]
        for pattern in patterns:
            match = re.search(pattern, html, re.IGNORECASE)
            if not match:
                continue
            try:
                return float(match.group(1))
            except Exception:
                continue
        return default

    def _extract_shrinkme_continue_hint(self, html: str, input_url: str) -> str | None:
        patterns = [
            r"https://themezon\.net/link\.php\?link=[A-Za-z0-9_-]+",
            r"link\.php\?link=([A-Za-z0-9_-]+)",
        ]
        for pattern in patterns:
            match = re.search(pattern, html, re.IGNORECASE)
            if not match:
                continue
            if pattern.startswith("https://"):
                return self._clean_url(match.group(0))
            return f"https://themezon.net/link.php?link={match.group(1)}"
        if "themezon.net/link.php" in html:
            alias = urlparse(input_url).path.strip("/")
            if alias:
                return f"https://themezon.net/link.php?link={alias}"
        return None

    def _resolve_shrinkme_themezon(self, input_url: str, continue_hint: str | None) -> dict[str, Any] | None:
        if not continue_hint:
            return None
        try:
            response = self.session.get(
                continue_hint,
                headers={"Referer": input_url},
                timeout=self.timeout,
                allow_redirects=True,
            )
        except Exception as exc:
            return {"status": 0, "message": str(exc)}

        result: dict[str, Any] = {
            "status": response.status_code,
            "url": response.url,
            "cookie_names": self._cookie_names(),
        }

        if "Invalid Access" in response.text or "Direct Access not Allowed" in response.text:
            result["message"] = "referer gate rejected"
            return result

        redirect_match = re.search(r'window\.location\.href\s*=\s*"([^"]+)"', response.text, re.IGNORECASE)
        if not redirect_match:
            return result

        wrapped_url = self._clean_url(redirect_match.group(1))
        result["wrapped_url"] = wrapped_url
        parsed = urlparse(wrapped_url)
        wrapped_target = unquote(parsed.query.split("url=", 1)[1].split("&", 1)[0]) if "url=" in parsed.query else None
        if wrapped_target:
            result["article_url"] = self._clean_url(wrapped_target)
            return result

        if parsed.netloc.lower().endswith("themezon.net") and parsed.path == "/":
            try:
                follow = self.session.get(
                    wrapped_url,
                    headers={"Referer": continue_hint},
                    timeout=self.timeout,
                    allow_redirects=False,
                )
                result["follow_status"] = follow.status_code
                result["follow_location"] = follow.headers.get("location")
                if follow.headers.get("location"):
                    result["article_url"] = self._clean_url(follow.headers["location"])
            except Exception as exc:
                result["follow_message"] = str(exc)
        return result

    def _resolve_shrinkme_direct_mrproblogger(self, input_url: str) -> dict[str, Any] | None:
        alias = urlparse(input_url).path.strip("/")
        if not alias:
            return None

        result: dict[str, Any] = {
            "alias": alias,
            "mode": "direct-mrproblogger",
        }
        mrproblogger_url = f"https://en.mrproblogger.com/{alias}"
        result["mrproblogger_url"] = mrproblogger_url

        try:
            response = self.session.get(
                mrproblogger_url,
                headers={"Referer": "https://themezon.net/"},
                timeout=self.timeout,
                allow_redirects=True,
            )
        except Exception as exc:
            result["message"] = f"mrproblogger direct page gagal: {exc}"
            return result

        soup = BeautifulSoup(response.text, "html.parser")
        runtime = self._extract_runtime_config(response.text)
        result["mrproblogger_status"] = response.status_code
        result["mrproblogger_final_url"] = response.url
        result["cookie_names_after_mrproblogger"] = self._cookie_names()
        result["mrproblogger_runtime"] = runtime

        form = soup.select_one("form#go-link")
        if not form:
            result["message"] = "mrproblogger direct form tidak ditemukan"
            return result

        hidden = self._extract_hidden_inputs(form)
        action = urljoin(response.url, form.get("action") or "/links/go")
        result["form_action"] = action
        result["hidden_names"] = sorted(hidden)

        try:
            counter_value = float(runtime.get("counter_value") or 12)
        except Exception:
            counter_value = 12.0

        first_wait_seconds = max(1.0, counter_value - 0.8)
        retry_interval_seconds = 0.5
        retry_deadline = time.time() + first_wait_seconds + 2.0
        result["submit_attempts"] = []
        time.sleep(first_wait_seconds)

        submit = None
        payload: dict[str, Any] | None = None
        while time.time() <= retry_deadline:
            waited_seconds = round(first_wait_seconds + max(0.0, time.time() - (retry_deadline - 2.0)), 2)
            try:
                submit = self.session.post(
                    action,
                    data=hidden,
                    headers={
                        "Referer": response.url,
                        "Origin": f"{urlparse(response.url).scheme}://{urlparse(response.url).netloc}",
                        "X-Requested-With": "XMLHttpRequest",
                        "Accept": "application/json, text/javascript, */*; q=0.01",
                    },
                    timeout=self.timeout,
                    allow_redirects=True,
                )
            except Exception as exc:
                result["message"] = f"mrproblogger direct submit gagal: {exc}"
                return result

            try:
                payload = submit.json()
            except Exception:
                payload = {"raw": submit.text[:400]}

            final_url = self._clean_url(str(payload.get("url") or "")) if isinstance(payload, dict) else None
            attempt_row = {
                "waited_seconds": waited_seconds,
                "status_code": submit.status_code,
                "payload_status": payload.get("status") if isinstance(payload, dict) else None,
                "payload_message": payload.get("message") if isinstance(payload, dict) else None,
                "payload_url": final_url,
            }
            result["submit_attempts"].append(attempt_row)
            if final_url:
                result["status"] = 1
                result["waited_seconds"] = waited_seconds
                result["submit_status"] = submit.status_code
                result["submit_payload"] = payload
                result["bypass_url"] = final_url
                result["message"] = str(payload.get("message") or "OK")
                return result
            if time.time() + retry_interval_seconds > retry_deadline:
                break
            time.sleep(retry_interval_seconds)

        result["waited_seconds"] = result["submit_attempts"][-1]["waited_seconds"] if result["submit_attempts"] else first_wait_seconds
        result["submit_status"] = submit.status_code if submit is not None else None
        result["submit_payload"] = payload or {}
        result["message"] = str(payload.get("message") or "mrproblogger direct submit tidak mengembalikan url final") if isinstance(payload, dict) else "mrproblogger direct submit tidak valid"
        return result

    def _resolve_shrinkme_mrproblogger(
        self,
        input_url: str,
        continue_hint: str | None,
        article_url: str | None,
    ) -> dict[str, Any] | None:
        alias = urlparse(input_url).path.strip("/")
        if not alias or not article_url:
            return None

        result: dict[str, Any] = {
            "alias": alias,
            "article_url": article_url,
        }

        result["article_status"] = "skipped"
        result["article_final_url"] = article_url
        result["cookie_names_after_article"] = self._cookie_names()
        themezon_referer = continue_hint or article_url or input_url

        try:
            themezon_next = self.session.post(
                "https://themezon.net/?redirect_to=random",
                data={"newwpsafelink": alias},
                headers={
                    "Referer": themezon_referer,
                    "Origin": "https://themezon.net",
                },
                timeout=self.timeout,
                allow_redirects=False,
            )
            result["themezon_next_status"] = themezon_next.status_code
            next_location = self._clean_url(themezon_next.headers.get("Location", "")) or None
            result["themezon_next_url"] = next_location
        except Exception as exc:
            result["message"] = f"themezon next hop gagal: {exc}"
            return result

        mrproblogger_url = f"https://en.mrproblogger.com/{alias}"
        mrproblogger_referer = result.get("themezon_next_url") or themezon_referer
        result["mrproblogger_url"] = mrproblogger_url
        result["mrproblogger_referer"] = mrproblogger_referer

        try:
            mrproblogger_response = self.session.get(
                mrproblogger_url,
                headers={"Referer": mrproblogger_referer},
                timeout=self.timeout,
                allow_redirects=True,
            )
        except Exception as exc:
            result["message"] = f"mrproblogger page gagal: {exc}"
            return result

        mrproblogger_soup = BeautifulSoup(mrproblogger_response.text, "html.parser")
        result["mrproblogger_status"] = mrproblogger_response.status_code
        result["mrproblogger_final_url"] = mrproblogger_response.url
        result["cookie_names_after_mrproblogger"] = self._cookie_names()
        runtime = self._extract_runtime_config(mrproblogger_response.text)
        result["mrproblogger_runtime"] = runtime

        form = mrproblogger_soup.select_one("form#go-link")
        if not form:
            result["message"] = "mrproblogger go-link form tidak ditemukan"
            return result

        hidden = self._extract_hidden_inputs(form)
        action = urljoin(mrproblogger_response.url, form.get("action") or "/links/go")
        result["form_action"] = action
        result["hidden_names"] = sorted(hidden)

        try:
            counter_value = int(runtime.get("counter_value") or 12)
        except Exception:
            counter_value = 12

        first_wait_seconds = max(1.0, float(counter_value) - 1.0)
        retry_interval_seconds = 0.5
        retry_deadline = time.time() + first_wait_seconds + 4.0
        result["submit_attempts"] = []
        time.sleep(first_wait_seconds)

        submit = None
        payload: dict[str, Any] | None = None
        while time.time() <= retry_deadline:
            waited_seconds = round(first_wait_seconds + max(0.0, time.time() - (retry_deadline - 4.0)), 2)
            try:
                submit = self.session.post(
                    action,
                    data=hidden,
                    headers={
                        "Referer": mrproblogger_response.url,
                        "Origin": f"{urlparse(mrproblogger_response.url).scheme}://{urlparse(mrproblogger_response.url).netloc}",
                        "X-Requested-With": "XMLHttpRequest",
                        "Accept": "application/json, text/javascript, */*; q=0.01",
                    },
                    timeout=self.timeout,
                    allow_redirects=True,
                )
            except Exception as exc:
                result["message"] = f"mrproblogger submit gagal: {exc}"
                return result

            try:
                payload = submit.json()
            except Exception:
                payload = {"raw": submit.text[:400]}

            final_url = self._clean_url(str(payload.get("url") or "")) if isinstance(payload, dict) else None
            attempt_row = {
                "waited_seconds": waited_seconds,
                "status_code": submit.status_code,
                "payload_status": payload.get("status") if isinstance(payload, dict) else None,
                "payload_message": payload.get("message") if isinstance(payload, dict) else None,
                "payload_url": final_url,
            }
            result["submit_attempts"].append(attempt_row)
            if final_url:
                result["waited_seconds"] = waited_seconds
                result["submit_status"] = submit.status_code
                result["submit_payload"] = payload
                result["status"] = 1
                result["bypass_url"] = final_url
                result["message"] = str(payload.get("message") or "OK")
                return result
            if time.time() + retry_interval_seconds > retry_deadline:
                break
            time.sleep(retry_interval_seconds)

        result["waited_seconds"] = result["submit_attempts"][-1]["waited_seconds"] if result.get("submit_attempts") else first_wait_seconds
        result["submit_status"] = submit.status_code if submit is not None else None
        result["submit_payload"] = payload or {}
        result["message"] = str(payload.get("message") or "mrproblogger submit tidak mengembalikan url final") if isinstance(payload, dict) else "mrproblogger submit tidak valid"
        return result

    def _is_cloudflare_challenge(self, response: requests.Response) -> bool:
        text = response.text.lower()
        return (
            response.status_code == 403
            and "cloudflare" in (response.headers.get("server", "").lower() + text)
            and "just a moment" in text
        )

    def _decode_google_wrapper(self, value: str) -> str | None:
        if not value:
            return None
        parsed = urlparse(value)
        if parsed.netloc.lower() not in {"google.com", "www.google.com"} or parsed.path != "/url":
            return self._clean_url(value)
        return self._clean_url(parse_qs(parsed.query).get("url", [""])[0]) or None

    def _decode_signed_json_cookie(self, value: str) -> dict[str, Any] | None:
        if not value or "." not in value:
            return None
        head = value.split(".", 1)[0]
        for candidate in (head, head + "=", head + "=="):
            try:
                text = base64.urlsafe_b64decode(candidate).decode("utf-8", errors="ignore")
                data = json.loads(text)
            except Exception:
                continue
            if isinstance(data, dict):
                return data
        return None

    def _pick_preferred_bypass_url(self, urls: list[str], input_url: str) -> str | None:
        source_host = urlparse(input_url).netloc.lower()
        ranked: list[str] = []
        for candidate in urls:
            parsed = urlparse(candidate)
            host = parsed.netloc.lower()
            if not host:
                continue
            if host == source_host:
                continue
            if any(host.endswith(blocked) for blocked in [
                "taboola.com",
                "advertisingcamps.com",
                "googlesyndication.com",
                "g.doubleclick.net",
                "dd133.com",
                "crn77.com",
                "googletagmanager.com",
                "themezon.net",
            ]):
                continue
            if re.search(r"\.(?:js|css|png|jpg|jpeg|webp|svg|gif|ico|woff2?|ttf|mp4)(?:$|[?#])", parsed.path, re.IGNORECASE):
                continue
            ranked.append(candidate)
        if not ranked:
            return None
        strong = [item for item in ranked if any(marker in item for marker in ["/links/back/", "/member/shortlinks/verify/"])]
        return strong[0] if strong else ranked[0]



    def _sfl_proxy_candidates(self) -> list[dict[str, str]]:
        candidates: list[dict[str, str]] = []
        env_proxy = os.getenv("SHORTLINK_BYPASS_SFL_PROXY", "").strip()
        if env_proxy:
            candidates.append({"http": env_proxy, "https": env_proxy})
        warp_proxy = os.getenv("SHORTLINK_BYPASS_WARP_PROXY", "http://127.0.0.1:40000").strip()
        if warp_proxy:
            candidates.append({"http": warp_proxy, "https": warp_proxy})
        deduped: list[dict[str, str]] = []
        seen: set[tuple[tuple[str, str], ...]] = set()
        for item in candidates:
            key = tuple(sorted(item.items()))
            if key not in seen:
                seen.add(key)
                deduped.append(item)
        return deduped

    def _is_cloudflare_block(self, response: Any, soup: BeautifulSoup | None = None) -> bool:
        title = ""
        if soup and soup.title and soup.title.string:
            title = soup.title.string.strip().lower()
        server = str(getattr(response, "headers", {}).get("server", "")).lower()
        text = str(getattr(response, "text", ""))[:2000].lower()
        if getattr(response, "status_code", None) in {403, 429} and "cloudflare" in (server + title + text):
            return True
        return "access denied" in title and "cloudflare" in title

    def _clean_url(self, value: str) -> str:
        return value.strip().strip('"\'').rstrip('.,);]')


def cli() -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Shortlink bypass engine")
    parser.add_argument("url", help="shortlink URL")
    parser.add_argument("--pretty", action="store_true", help="pretty JSON")
    args = parser.parse_args()

    engine = ShortlinkBypassEngine()
    result = engine.analyze(args.url)
    if args.pretty:
        print(json.dumps(result.to_dict(), indent=2, ensure_ascii=False))
    else:
        print(json.dumps(result.to_dict(), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(cli())
