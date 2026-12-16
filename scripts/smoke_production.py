#!/usr/bin/env python
"""Production smoke test — the hourly canary (2026-12-16).

Vercel gives no uptime alerting on the Hobby plan, so a broken deploy or a
runtime 500 was previously discovered by a customer. This script is the
scheduled probe behind ``.github/workflows/smoke.yml`` (hourly cron).

What it proves per request:
  * the endpoint answers HTTP 200 (not a Vercel error page, not a 5xx), and
  * the body contains markers that only a *rendered* page has — a generic
    error/edge page can return 200 with none of them.

``/admin/login/`` is included on purpose: admin auth is the most privileged
surface, and a 500 there (e.g. a broken template/tag) is invisible to visitors.

Standard library only, no secrets, read-only (GET). Exit code 0 = all checks
passed, 1 = at least one failed.

Usage:
    python scripts/smoke_production.py
    python scripts/smoke_production.py --base-url https://solar-one-website.vercel.app
    SMOKE_BASE_URL=https://www.solaronelighting.com python scripts/smoke_production.py
"""
import argparse
import os
import sys
import urllib.error
import urllib.request

DEFAULT_BASE_URL = os.environ.get(
    'SMOKE_BASE_URL', 'https://www.solaronelighting.com').rstrip('/')
USER_AGENT = 'SolarOne-Smoke/1.0 (+https://www.solaronelighting.com)'
DEFAULT_TIMEOUT = 20

# name -> substrings the response body MUST contain.
#
# Markers are deliberately structural (``<title>``, ``<nav``, form field names)
# rather than copy: translated strings change per locale and would make the
# canary flaky, but a page that rendered the site chrome always has <title>
# and the main <nav>, and the contact form always posts these field names
# (pages/views/views_contact.py reads exactly them).
MARKERS = {
    'home': ['<title>', '<nav'],
    'products': ['<title>', '<nav'],
    'projects': ['<title>', '<nav'],
    'contact': ['<form', 'name="email"', 'name="message"'],
    'sitemap': ['<urlset'],
    'llm_txt': ['SolarOne'],
    # Admin's own login form (not an i18n-prefixed route).
    'admin_login': ['<form', 'name="username"'],
}

# (name, path) — the checklist the workflow expects to be probed.
ENDPOINTS = [
    ('home', '/'),
    ('products', '/products/'),
    ('projects', '/projects/'),
    ('contact', '/contact/'),
    ('sitemap', '/sitemap.xml'),
    ('llm_txt', '/llm.txt'),
    ('admin_login', '/admin/login/'),
]


def evaluate(name, status, body):
    """Return ``[(label, ok), ...]`` for one endpoint.

    Pure (no I/O, no globals) so the guards can feed it fixed HTML, a real
    Django test-client render, or a failure case and assert the verdict.
    """
    rows = [('status_200', status == 200)]
    for marker in MARKERS[name]:
        rows.append(('contains %s' % marker, marker in (body or '')))
    return rows


def fetch(url, timeout=DEFAULT_TIMEOUT):
    """GET *url*. Returns ``(status, body)``; network errors become ``(-1, '')``."""
    req = urllib.request.Request(url, headers={'User-Agent': USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            charset = resp.headers.get_content_charset() or 'utf-8'
            return resp.getcode(), resp.read().decode(charset, 'replace')
    except urllib.error.HTTPError as exc:
        # A 5xx still has a body, but never the markers we need; keep the code
        # so the report shows what actually came back.
        return exc.code, ''
    except Exception as exc:  # DNS / TLS / timeout
        sys.stderr.write('ERR %s: %r\n' % (url, exc))
        return -1, ''


def run(base_url=DEFAULT_BASE_URL, fetcher=fetch):
    """Probe every endpoint and print one line per check. Returns the exit code."""
    base = base_url.rstrip('/')
    failures = []
    print('== SolarOne production smoke: %s ==' % base)
    for name, path in ENDPOINTS:
        status, body = fetcher(base + path)
        for label, ok in evaluate(name, status, body):
            print('  [%s] %-12s %-28s %s (HTTP %s)'
                  % ('PASS' if ok else 'FAIL', name, label, path, status))
            if not ok:
                failures.append((name, label, path, status))
    print('== Summary ==')
    if failures:
        for name, label, path, status in failures:
            print('  FAIL: %s / %s (%s, HTTP %s)' % (name, label, path, status))
        print('RESULT: %d failure(s)' % len(failures))
        return 1
    print('RESULT: all %d endpoints healthy' % len(ENDPOINTS))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description='Hourly production smoke test.')
    ap.add_argument('--base-url', default=DEFAULT_BASE_URL,
                    help='site origin to probe (default: %(default)s)')
    ap.add_argument('--timeout', type=float, default=DEFAULT_TIMEOUT,
                    help='per-request timeout in seconds (default: %(default)s)')
    args = ap.parse_args(argv)
    return run(args.base_url, fetcher=lambda url: fetch(url, timeout=args.timeout))


if __name__ == '__main__':
    sys.exit(main())
