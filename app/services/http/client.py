"""HTTP client – real requests via httpx/requests, timed."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Dict, Optional

from app.core.logging import get_logger

logger = get_logger(__name__)

try:
    import httpx
    HAS_HTTPX = True
except ImportError:
    HAS_HTTPX = False

import requests


@dataclass
class HttpResponse:
    status_code: int = 0
    reason: str = ""
    headers: Dict[str, str] = field(default_factory=dict)
    body: str = ""
    body_bytes: int = 0
    elapsed_ms: float = 0.0
    url: str = ""
    ok: bool = False
    error: str = ""
    redirect_chain: list = field(default_factory=list)


class HttpClient:
    def request(
        self,
        method: str,
        url: str,
        headers: Optional[Dict[str, str]] = None,
        body: Optional[str] = None,
        timeout: float = 15.0,
        follow_redirects: bool = True,
        verify_tls: bool = True,
    ) -> HttpResponse:
        method = method.upper().strip()
        if not url.startswith(("http://", "https://")):
            url = "https://" + url

        t0 = time.perf_counter()
        result = HttpResponse(url=url)
        try:
            if HAS_HTTPX:
                with httpx.Client(
                    timeout=timeout,
                    follow_redirects=follow_redirects,
                    verify=verify_tls,
                ) as client:
                    resp = client.request(method, url, headers=headers or {}, content=body)
                    result.status_code = resp.status_code
                    result.reason = resp.reason_phrase or ""
                    result.headers = {k: v for k, v in resp.headers.items()}
                    result.body = resp.text[:500_000]
                    result.body_bytes = len(resp.content)
                    result.ok = resp.is_success
                    result.redirect_chain = [str(u) for u in resp.history] if resp.history else []
            else:
                resp = requests.request(
                    method,
                    url,
                    headers=headers or {},
                    data=body,
                    timeout=timeout,
                    allow_redirects=follow_redirects,
                    verify=verify_tls,
                )
                result.status_code = resp.status_code
                result.reason = resp.reason or ""
                result.headers = dict(resp.headers)
                result.body = resp.text[:500_000]
                result.body_bytes = len(resp.content)
                result.ok = resp.ok
                result.redirect_chain = [r.url for r in resp.history]
        except Exception as exc:
            result.error = str(exc)
            result.ok = False
            logger.debug("HTTP %s %s failed: %s", method, url, exc)
        result.elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
        return result


def http_security_probe(url: str, timeout: float = 10.0) -> dict:
    """Module-level redirect/cookie probe – real HTTP only."""
    import ssl
    import urllib.error
    import urllib.request
    from urllib.parse import urljoin
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    chain = []
    current = url
    for _ in range(10):
        try:
            req = urllib.request.Request(current, method="GET", headers={"User-Agent": "ShM-Suite"})
            ctx = ssl.create_default_context()
            opener = urllib.request.build_opener(urllib.request.HTTPSHandler(context=ctx))
            with opener.open(req, timeout=timeout) as resp:
                chain.append({"url": current, "status": resp.status})
                cookies = resp.headers.get_all("Set-Cookie") or []
                flags = [{"raw": c[:120], "secure": "secure" in c.lower(), "httponly": "httponly" in c.lower()} for c in cookies]
                return {"ok": True, "chain": chain, "final_url": current, "status": resp.status, "cookies": flags, "server": resp.headers.get("Server", "")}
        except urllib.error.HTTPError as e:
            if e.code in (301, 302, 303, 307, 308):
                loc = e.headers.get("Location", "")
                chain.append({"url": current, "status": e.code, "location": loc})
                if not loc:
                    break
                current = urljoin(current, loc)
                continue
            return {"ok": False, "error": str(e), "chain": chain}
        except Exception as exc:
            return {"ok": False, "error": str(exc), "chain": chain}
    return {"ok": False, "error": "too many redirects", "chain": chain}
