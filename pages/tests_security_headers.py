"""Guards for Permissions-Policy / Cross-Origin-Resource-Policy (2026-12-16).

Background: measured on production 2026-12-16, every response already carried
CSP (nonce), HSTS, X-Content-Type-Options, Referrer-Policy,
X-Frame-Options: DENY and COOP: same-origin — but neither Permissions-Policy
nor Cross-Origin-Resource-Policy. Django ships a SECURE_* setting for the other
headers and none for these two, so
``pages.middleware.ContentSecurityPolicyMiddleware`` now appends both to every
application response. Decision record:
``docs/security-response-headers-decision-2026-12-16.md``.

What this module pins:

* the exact directive list (every directive is an empty allowlist, so
  re-enabling a capability in the middleware forces a rewrite of the expected
  string here rather than silently loosening the header);
* presence on a real HTML page, on an i18n-prefixed page, and on an error
  document (a 404 body is still a document a browser executes);
* no clobbering of a value an upstream view/middleware already set — but the
  two new headers must still land when CSP itself was overridden (that is the
  regression the ``return response``-early structure used to hide);
* static assets do NOT inherit them: ``/static/`` is served by WhiteNoise
  locally and straight from ``public/`` by the Vercel edge in production, so it
  never passes through this middleware.
"""

import re

from django.http import HttpResponse
from django.test import RequestFactory, SimpleTestCase

from pages.middleware import (
    CROSS_ORIGIN_RESOURCE_POLICY,
    PERMISSIONS_POLICY,
    ContentSecurityPolicyMiddleware,
)

#: Hardcoded on purpose: this is the contract, not a mirror of the code. A
#: directive removed from (or added to) the middleware must be reflected here.
EXPECTED_PERMISSIONS_POLICY = (
    'autoplay=(), '
    'browsing-topics=(), '
    'camera=(), '
    'fullscreen=(), '
    'geolocation=(), '
    'interest-cohort=(), '
    'microphone=(), '
    'payment=(), '
    'usb=()'
)

#: Capabilities the audit explicitly required to be off. ``fullscreen`` /
#: ``autoplay`` are in the list because a grep over templates/ + static/ found
#: no Fullscreen API call, no <video>/<audio>, and the carousel "autoplay"
#: toggles are JS timers over <img> slides (unaffected by the directive).
REQUIRED_DISABLED_DIRECTIVES = {
    'geolocation',
    'camera',
    'microphone',
    'payment',
    'usb',
    'interest-cohort',
    'fullscreen',
    'autoplay',
}


class PermissionsPolicyResponseTests(SimpleTestCase):
    """The header must be on real responses, with exactly these directives."""

    # ``/`` renders get_common_context(), which reads SiteConfig from the DB.
    databases = {'default'}

    def test_home_page_carries_the_exact_policy(self):
        resp = self.client.get('/')
        self.assertEqual(resp.status_code, 200)
        value = resp.headers.get('Permissions-Policy')
        self.assertIsNotNone(value, 'home page is missing Permissions-Policy')
        self.assertEqual(value, EXPECTED_PERMISSIONS_POLICY)
        # The module constant and the literal above must agree, otherwise the
        # middleware could drift while this guard stays green.
        self.assertEqual(PERMISSIONS_POLICY, EXPECTED_PERMISSIONS_POLICY)

    def test_every_directive_is_an_empty_allowlist(self):
        names = set()
        for directive in EXPECTED_PERMISSIONS_POLICY.split(', '):
            match = re.fullmatch(r'([a-z][a-z-]*)=\(\)', directive)
            self.assertIsNotNone(
                match,
                'directive %r is not an empty allowlist ()' % directive)
            names.add(match.group(1))
        # An empty allowlist on every directive is what makes this header a
        # real restriction; ``*`` or ``(self)`` would quietly re-enable it.
        self.assertEqual(names, set(
            d.split('=')[0] for d in EXPECTED_PERMISSIONS_POLICY.split(', ')))
        self.assertTrue(
            REQUIRED_DISABLED_DIRECTIVES <= names,
            'missing required directives: %s'
            % (REQUIRED_DISABLED_DIRECTIVES - names))

    def test_translated_page_carries_it_too(self):
        resp = self.client.get('/fr/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.headers.get('Permissions-Policy'),
                         EXPECTED_PERMISSIONS_POLICY)

    def test_error_document_carries_it(self):
        resp = self.client.get('/definitely-not-a-real-page/')
        self.assertEqual(resp.status_code, 404)
        self.assertEqual(resp.headers.get('Permissions-Policy'),
                         EXPECTED_PERMISSIONS_POLICY)
        self.assertEqual(resp.headers.get('Cross-Origin-Resource-Policy'),
                         CROSS_ORIGIN_RESOURCE_POLICY)

    def test_admin_login_page_carries_it(self):
        # Admin swaps the CSP for a permissive one; the two new headers are
        # independent of that branch and must still be present.
        resp = self.client.get('/admin/login/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.headers.get('Permissions-Policy'),
                         EXPECTED_PERMISSIONS_POLICY)


class CrossOriginResourcePolicyResponseTests(SimpleTestCase):
    """CORP must be ``same-origin`` — the tighter of the two usable values."""

    databases = {'default'}

    def test_home_page_is_same_origin(self):
        resp = self.client.get('/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.headers.get('Cross-Origin-Resource-Policy'),
                         'same-origin')

    def test_constant_pins_the_decision(self):
        # ``cross-origin`` would let any third-party site pull this document in
        # as a subresource, which is exactly what X-Frame-Options: DENY /
        # frame-ancestors 'none' already refuse. Changing this is a product
        # decision, not a tweak — assert it explicitly.
        self.assertEqual(CROSS_ORIGIN_RESOURCE_POLICY, 'same-origin')

    def test_does_not_break_the_existing_csp(self):
        resp = self.client.get('/')
        self.assertIn("'nonce-", resp.headers.get('Content-Security-Policy', ''))


class UpstreamOverrideTests(SimpleTestCase):
    """A view/middleware that set these headers keeps its value."""

    def _run(self, path, response):
        middleware = ContentSecurityPolicyMiddleware(lambda request: response)
        return middleware(RequestFactory().get(path))

    def test_upstream_values_are_preserved(self):
        response = HttpResponse('ok')
        response['Permissions-Policy'] = 'geolocation=(self)'
        response['Cross-Origin-Resource-Policy'] = 'cross-origin'
        out = self._run('/', response)
        self.assertEqual(out.headers['Permissions-Policy'],
                         'geolocation=(self)')
        self.assertEqual(out.headers['Cross-Origin-Resource-Policy'],
                         'cross-origin')

    def test_headers_land_even_when_csp_was_already_set(self):
        # Regression guard: the middleware used to ``return response`` as soon
        # as CSP existed, which would have skipped both new headers entirely.
        response = HttpResponse('ok')
        response['Content-Security-Policy'] = "default-src 'none'"
        out = self._run('/', response)
        self.assertEqual(out.headers['Content-Security-Policy'],
                         "default-src 'none'")
        self.assertEqual(out.headers['Permissions-Policy'],
                         EXPECTED_PERMISSIONS_POLICY)
        self.assertEqual(out.headers['Cross-Origin-Resource-Policy'],
                         'same-origin')


class StaticAssetHeaderIsolationTests(SimpleTestCase):
    """Static bytes never pass through the middleware, so they keep their own set.

    Locally WhiteNoise short-circuits ``/static/`` before the CSP middleware
    runs; in production Vercel serves ``public/static`` from its edge CDN.
    Asserting the absence here is what stops somebody from moving WhiteNoise
    behind the middleware (which would hand document-only headers to assets
    that vercel.json pins as one-year immutable).
    """

    def test_static_asset_does_not_inherit_document_headers(self):
        resp = self.client.get('/static/css/base.css')
        self.assertEqual(resp.status_code, 200,
                         'WhiteNoise did not serve the asset; the guard below '
                         'would pass vacuously')
        self.assertNotIn('Permissions-Policy', resp.headers)
        self.assertNotIn('Cross-Origin-Resource-Policy', resp.headers)
