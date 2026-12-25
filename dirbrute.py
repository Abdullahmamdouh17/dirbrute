#!/usr/bin/env python3
"""
dirbrute - threaded directory and file brute forcer for authorised web testing.

Sends one request per wordlist entry, in parallel, and reports what came back.
Filters let you hide the noise a catch-all (200-for-everything) server produces.

No third-party dependencies: Python 3.8+ standard library only.

Use only on sites you own or are authorised to test.
"""
from __future__ import annotations

import argparse
import http.client
import json
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

UA = "dirbrute/1.0 (+authorised security testing)"

DEFAULT_WORDLIST = """admin login wp-admin administrator phpmyadmin backup backups
config .git .env .git/config api api/v1 uploads images css js includes src assets
test tests dev staging old tmp temp logs log db database sql dump export download
downloads private secret secrets server-status phpinfo robots.txt sitemap.xml
crossdomain.xml .well-known/security.txt""".split()

_print_lock = threading.Lock()


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Report 3xx as-is instead of following it, so redirects show up as findings."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_opener = urllib.request.build_opener(_NoRedirect)


def build_url(base: str, word: str, extensions: list[str]) -> list[str]:
    base = base.rstrip("/")
    if not extensions:
        return [f"{base}/{word.lstrip('/')}"]
    return [f"{base}/{word.lstrip('/')}{ext}" for ext in extensions]


def probe(url: str, timeout: float, method: str, headers: dict[str, str]) -> tuple[int, int, str]:
    """Return (status, body length, redirect target) for one URL. Never follows redirects."""
    req = urllib.request.Request(url, method=method, headers={"User-Agent": UA, **headers})
    try:
        with _opener.open(req, timeout=timeout) as resp:
            body = resp.read() if method != "HEAD" else b""
            return resp.status, len(body), resp.headers.get("Location", "")
    except urllib.error.HTTPError as exc:
        body = b""
        if method != "HEAD":
            try:
                body = exc.read()
            except Exception:
                pass
        return exc.code, len(body), exc.headers.get("Location", "") if exc.headers else ""
    except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as exc:
        return 0, 0, str(exc)[:60]


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Threaded directory/file brute forcer. Reports status, size and redirects.",
        epilog="Only use against hosts you own or have written permission to test.",
    )
    parser.add_argument("-u", "--url", required=True, help="target base URL, e.g. https://example.com")
    parser.add_argument("-w", "--wordlist", help="wordlist file, one path per line (default: built-in list)")
    parser.add_argument("-x", "--extensions", default="", help="comma separated extensions, e.g. php,html,bak")
    parser.add_argument("-t", "--threads", type=int, default=20, help="concurrent requests (default 20)")
    parser.add_argument("--timeout", type=float, default=10.0, help="per-request timeout in seconds")
    parser.add_argument("-m", "--method", default="GET", choices=["GET", "HEAD"], help="HTTP method (default GET)")
    parser.add_argument("-s", "--show", default="", help="only show these status codes, e.g. 200,301,403")
    parser.add_argument("--hide-status", default="404", help="status codes to hide (default 404)")
    parser.add_argument("--hide-size", default="", help="hide responses of these body sizes, e.g. 0,1234")
    parser.add_argument("-H", "--header", action="append", default=[], help="extra header, e.g. 'Cookie: a=b'")
    parser.add_argument("--delay", type=float, default=0.0, help="seconds to sleep between requests per thread")
    parser.add_argument("-o", "--output", help="write findings to a JSON file")
    parser.add_argument("--json", action="store_true", help="print findings as JSON")
    args = parser.parse_args()

    words = DEFAULT_WORDLIST
    if args.wordlist:
        with open(args.wordlist, encoding="utf-8") as fh:
            words = [w.strip() for w in fh if w.strip() and not w.startswith("#")]

    extensions = [e if e.startswith(".") else "." + e for e in args.extensions.split(",") if e.strip()]
    show = {int(c) for c in args.show.split(",") if c.strip()}
    hide = {int(c) for c in args.hide_status.split(",") if c.strip()}
    hide_sizes = {int(c) for c in args.hide_size.split(",") if c.strip()}
    headers = dict(h.split(":", 1) for h in args.header if ":" in h)

    targets = [u for w in words for u in build_url(args.url, w, extensions)]
    print(f"[*] {len(targets)} requests, {args.threads} threads, {args.method}", file=sys.stderr)

    def work(url: str) -> tuple[str, int, int, str]:
        if args.delay:
            import time

            time.sleep(args.delay)
        status, size, location = probe(url, args.timeout, args.method, headers)
        return url, status, size, location

    findings = []
    with ThreadPoolExecutor(max_workers=args.threads) as pool:
        for url, status, size, location in pool.map(work, targets):
            if status == 0:
                continue
            if show and status not in show:
                continue
            if not show and status in hide:
                continue
            if size in hide_sizes:
                continue
            findings.append({"url": url, "status": status, "bytes": size, "location": location})
            line = f"{status:<4} {size:>7}b  {url}"
            if location:
                line += f"  ->  {location}"
            with _print_lock:
                print(line)

    if args.json:
        print(json.dumps(findings, indent=2))
    if args.output:
        with open(args.output, "w", encoding="utf-8") as fh:
            json.dump(findings, fh, indent=2)
    print(f"[*] {len(findings)} findings out of {len(targets)} requests", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
