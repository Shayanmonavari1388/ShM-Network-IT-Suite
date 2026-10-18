"""Local developer utilities – pure Python, offline."""

from __future__ import annotations

import base64
import hashlib
import json
import re
import uuid
from datetime import datetime, timezone
from typing import Tuple
from urllib.parse import quote, unquote, urlparse


class DevTools:
    @staticmethod
    def json_format(text: str, indent: int = 2) -> str:
        obj = json.loads(text)
        return json.dumps(obj, indent=indent, ensure_ascii=False)

    @staticmethod
    def json_validate(text: str) -> Tuple[bool, str]:
        try:
            json.loads(text)
            return True, "Valid JSON"
        except Exception as exc:
            return False, str(exc)

    @staticmethod
    def base64_encode(text: str) -> str:
        return base64.b64encode(text.encode("utf-8")).decode("ascii")

    @staticmethod
    def base64_decode(text: str) -> str:
        return base64.b64decode(text.encode("ascii")).decode("utf-8", errors="replace")

    @staticmethod
    def url_encode(text: str) -> str:
        return quote(text, safe="")

    @staticmethod
    def url_decode(text: str) -> str:
        return unquote(text)

    @staticmethod
    def url_parse(url: str) -> dict:
        u = urlparse(url)
        return {
            "scheme": u.scheme,
            "netloc": u.netloc,
            "path": u.path,
            "params": u.params,
            "query": u.query,
            "fragment": u.fragment,
        }

    @staticmethod
    def hash_text(text: str, algo: str = "sha256") -> str:
        h = hashlib.new(algo)
        h.update(text.encode("utf-8"))
        return h.hexdigest()

    @staticmethod
    def uuid4() -> str:
        return str(uuid.uuid4())

    @staticmethod
    def timestamp_now() -> dict:
        now = datetime.now(timezone.utc)
        return {
            "iso": now.isoformat(),
            "unix": int(now.timestamp()),
            "unix_ms": int(now.timestamp() * 1000),
        }

    @staticmethod
    def regex_test(pattern: str, text: str, flags: int = 0) -> list:
        return [m.group(0) for m in re.finditer(pattern, text, flags)]


def file_hashes(path: str) -> dict:
    import hashlib
    from pathlib import Path as P
    p = P(path)
    if not p.is_file():
        return {"error": "not a file"}
    data = p.read_bytes()
    return {
        "path": str(p),
        "size": len(data),
        "md5": hashlib.md5(data).hexdigest(),
        "sha1": hashlib.sha1(data).hexdigest(),
        "sha256": hashlib.sha256(data).hexdigest(),
    }
