"""Content-Security-Policy that allows only the inline code shipped in the frontend."""

from __future__ import annotations

import base64
import hashlib
from html.parser import HTMLParser
from pathlib import Path


class _InlineCode(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.sources: list[str] = []
        self._script: list[str] | None = None

    def handle_starttag(self, tag, attrs):
        if tag == "script" and not dict(attrs).get("src"):
            self._script = []
        self.sources += [value for name, value in attrs if name.startswith("on") and value]

    def handle_data(self, data):
        if self._script is not None:
            self._script.append(data)

    def handle_endtag(self, tag):
        if tag == "script" and self._script is not None:
            self.sources.append("".join(self._script))
            self._script = None


def build_csp(frontend_root: Path) -> str:
    parser = _InlineCode()
    for page in sorted(frontend_root.rglob("*.html")):
        # read_text normalises CRLF to LF, as browsers do before hashing.
        parser.feed(page.read_text(encoding="utf-8"))
        parser.close()
        parser.reset()
    hashes = sorted(
        {f"'sha256-{base64.b64encode(hashlib.sha256(s.encode()).digest()).decode()}'" for s in parser.sources}
    )
    return (
        "default-src 'self'; img-src 'self' data: blob: https://lh3.googleusercontent.com; "
        "style-src 'self' 'unsafe-inline'; "
        f"script-src 'self' 'unsafe-hashes' {' '.join(hashes)}; "
        "connect-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'"
    )
