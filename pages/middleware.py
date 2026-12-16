import secrets
import time

from django.conf import settings
from django.core.cache import cache
from django.http import HttpResponse, HttpResponsePermanentRedirect

from pages.ip import get_client_ip


# ============ PERMISSIONS-POLICY & CROSS-ORIGIN-RESOURCE-POLICY (2026-12-16) ============
# Django has a SECURE_* setting for nearly every response security header but
# none for these two, so they are emitted by the same middleware that already
# owns the CSP header — one place owns "static security headers on every app
# response". Deliberately NOT a vercel.json `headers` block: that can only match
# paths, would not see per-request state (admin vs public CSP), and would drift
# away from the CSP/COOP/XFO set Django emits.
#
# Every directive is an empty allowlist `()`, i.e. the capability is disabled
# for this document *and* for frames it embeds. Verified unused before
# disabling (grep over templates/ + static/): no <video>, <audio> or <iframe>;
# no navigator.geolocation / getUserMedia / PaymentRequest / navigator.usb.
# `fullscreen=()` is safe because nothing calls Element.requestFullscreen()
# (browser F11 is not the Fullscreen API). `autoplay=()` governs
# HTMLMediaElement playback only — the `.hero-autoplay-toggle` /
# `.ps-autoplay-toggle` controls are plain JS timers over <img> slides and are
# unaffected. `interest-cohort` is the (deprecated) FLoC/Topics opt-out that
# still ships in older Chrome; `browsing-topics` is the name Chrome 115+
# actually honours, so both are listed — they line up with the Consent Mode v2
# default-deny already emitted in base.html.
PERMISSIONS_POLICY = (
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

#: `same-origin`, not `cross-origin`: CORP isolates *this response* for no-cors
#: consumers. `cross-origin` would let any third-party page pull this document in
#: as a subresource (<embed>, <object>, <img src="/contact/">) and inspect bytes
#: we already refuse to frame (X-Frame-Options: DENY / frame-ancestors 'none');
#: nothing here is meant to be fetched cross-origin, so `same-origin` is the
#: strictly tighter of the two.
#:
#: SEO / social previews are unaffected: Googlebot and the OG/Twitter fetchers
#: request the page and the og:image URL as *top-level* navigations, and CORP is
#: only enforced for subresource loads. Static assets under /static/ never carry
#: this header at all — Vercel serves them straight out of public/ without
#: touching the Django process — so their one-year immutable rule and any
#: external image hotlinking keep working exactly as before.
CROSS_ORIGIN_RESOURCE_POLICY = 'same-origin'


class ContentSecurityPolicyMiddleware:
    """Emit a per-request Content-Security-Policy header (v1.5.9, E1; nonce v1.6.2).

    Since 2026-12-16 it also emits ``Permissions-Policy`` and
    ``Cross-Origin-Resource-Policy`` (module constants above) — see
    ``docs/security-response-headers-decision-2026-12-16.md`` for the why.

    A cryptographic nonce is generated for every request and injected into both
    the CSP header (``script-src 'nonce-<n>'``) and the templates via
    ``request.csp_nonce`` (exposed through the ``request`` context processor as
    ``{{ request.csp_nonce }}``). Inline ``<script>``/``<style>`` blocks carry the
    matching nonce attribute; inline event-handler attributes (onclick=, onerror=)
    cannot be nonced and were refactored to addEventListener in base.html, which
    lets us drop ``'unsafe-inline'`` from script-src and close the main XSS vector.
    style-src keeps ``'unsafe-inline'`` because of ubiquitous inline ``style=``
    attributes.

    The policy template is read from ``settings.CONTENT_SECURITY_POLICY`` and the
    literal ``__NONCE__`` placeholder is replaced with the request nonce. The
    header is only set when absent, so an upstream middleware / view can override.

    Django's admin relies on inline scripts / event handlers (``'unsafe-inline'``)
    and is exempted with a permissive policy so the strict nonce CSP does not
    break the admin UI.
    """

    # Permissive policy for Django admin, which cannot use our per-request nonce.
    _ADMIN_POLICY = (
        "default-src 'self'; "
        "img-src 'self' data:; "
        "style-src 'self' 'unsafe-inline'; "
        "script-src 'self' 'unsafe-inline'; "
        "font-src 'self'; "
        "connect-src 'self'; "
        "frame-ancestors 'self'"
    )

    def __init__(self, get_response):
        self.get_response = get_response
        self._policy = getattr(settings, 'CONTENT_SECURITY_POLICY', '')

    def __call__(self, request):
        nonce = secrets.token_urlsafe(16)
        request.csp_nonce = nonce
        response = self.get_response(request)
        if 'Content-Security-Policy' not in response:
            if request.path.startswith('/admin/'):
                response['Content-Security-Policy'] = self._ADMIN_POLICY
            elif self._policy:
                response['Content-Security-Policy'] = self._policy.replace(
                    '__NONCE__', nonce)
        # Independent of the CSP branch above: a view that set its own policy
        # must still end up with a Permissions-Policy / CORP. Both respect an
        # upstream value, so a view or a future middleware can override them
        # without touching this code.
        if 'Permissions-Policy' not in response:
            response['Permissions-Policy'] = PERMISSIONS_POLICY
        if 'Cross-Origin-Resource-Policy' not in response:
            response['Cross-Origin-Resource-Policy'] = CROSS_ORIGIN_RESOURCE_POLICY
        return response


class DefaultLanguagePrefixRedirectMiddleware:
    """301 ``/en/…`` → ``/…`` (v1.10.31, iron law #52).

    ``i18n_patterns(..., prefix_default_language=False)`` means English pages
    carry no language prefix, so any ``/en/…`` URL is a dead 404 on the wire —
    a stale external backlink still pointing at ``/en/products/fl4m/`` would
    leak its link equity into that 404. This middleware strips the default
    prefix *before* URL resolution and issues a permanent redirect to the
    canonical prefixless path, preserving the query string.

    The match is exactly ``/en`` or a ``/en/`` prefix — never a bare ``/en``
    prefix match — so ``/energy/`` or ``/english/`` are untouched, and the
    real language prefixes (``/fr/`` ``/es/`` ``/de/`` ``/ru/`` ``/ar/``) are
    untouched because their second segment is not ``en``.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        path = request.path_info
        if path == '/en':
            target = '/'
        elif path.startswith('/en/'):
            target = path[3:]  # drop the leading '/en'
            if not target:
                target = '/'
        else:
            return self.get_response(request)

        qs = request.META.get('QUERY_STRING', '')
        if qs:
            target += '?' + qs
        return HttpResponsePermanentRedirect(target)


# ============ ADMIN LOGIN THROTTLE (2026-12-16) ============
# Motivation: measured in production on 2026-12-16 — five consecutive wrong
# passwords against /admin/login/ all came back 200, with no 429, no
# Retry-After, no captcha and no lockout. Django's admin login had no
# application-layer brake at all, i.e. an unlimited online password-guessing
# surface for the most privileged page on the site.
#
# 🔴 Honest scope (do not oversell this as a hard boundary):
#   * The counter lives in `cache` (LocMemCache on Vercel — see settings.CACHES).
#     Every serverless instance keeps its own copy, and a cold instance starts
#     from zero, so a distributed attacker gets up to `MAX_FAILURES` attempts
#     *per instance* rather than per IP globally.
#   * The IP key is the left-most X-Forwarded-For hop (pages/ip.py), which the
#     client can influence on some proxies; a spoofed header resets the bucket.
#   * Nothing here is persisted: a redeploy clears the counters.
# The real distributed brake has to be the Vercel Firewall rate limit rules
# (deploy/vercel/*.json — applied from the dashboard/REST API, see
# docs/vercel-edge-rate-limit-runbook.md). This middleware is
# defense-in-depth: it makes online guessing slower and noisier even when the
# edge rule is missing, misconfigured, or the request never reaches the edge
# (curl straight to the function, local dev, preview deploys).

#: Error page body for a locked-out request. Deliberately static English: it is
#: attacker-facing, and adding it to the gettext catalogue would create
#: translation debt for a page a legitimate admin should never see.
_ADMIN_LOGIN_LOCKED_BODY = (
    '<!doctype html><html lang="en"><head><meta charset="utf-8">'
    '<title>Too many failed sign-in attempts</title></head><body>'
    '<h1>Too many failed sign-in attempts</h1>'
    '<p>Sign-in from this address is temporarily blocked after repeated '
    'failures. Please wait and try again later.</p>'
    '</body></html>'
)


def admin_login_cache_key(ip):
    """Cache key for the failure counter of *ip* (public for tests)."""
    return 'admin_login_fail:%s' % (ip or 'unknown')


def _admin_login_retry_after(state, window):
    """Seconds until the failure window expires (1 <= n <= window)."""
    last_failure = float(state.get('ts') or 0)
    remaining = window - (time.time() - last_failure)
    return max(1, int(round(remaining)))


class AdminLoginRateLimitMiddleware:
    """Progressive delay after N failures, hard 429 after M failures.

    Behaviour, keyed by client IP (language prefixes such as ``/fr/admin/login/``
    are matched too, because the check is a path *suffix*):

    * failures < ``ADMIN_LOGIN_DELAY_AFTER``  -> request runs untouched.
    * failures >= ``ADMIN_LOGIN_DELAY_AFTER`` -> the request is delayed by
      ``step * (failures - delay_after + 1)`` seconds, capped at
      ``ADMIN_LOGIN_DELAY_MAX``, before Django sees it. Slows a brute-forcer
      without ever being able to *let one through* faster than baseline.
    * failures >= ``ADMIN_LOGIN_MAX_FAILURES`` -> 429 + ``Retry-After``, and the
      request never reaches the login view.
    * a 302 from the login view (successful sign-in) clears the counter, so a
      legitimate admin who mistyped a few times is not punished afterwards.

    Only ``POST`` to the login path is counted; ``GET /admin/login/`` (the form
    itself) is never throttled, so a locked-out user can still load the page and
    read the message once the window expires.

    Settings are read per request (not cached in ``__init__``) so
    ``override_settings`` works in tests without rebuilding the middleware
    chain, and so env-var tuning takes effect without touching code.
    """

    #: Only this path suffix is throttled; i18n_patterns adds /fr/, /ar/, … .
    LOGIN_PATH_SUFFIX = '/admin/login/'

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if not getattr(settings, 'ADMIN_LOGIN_THROTTLE_ENABLED', True):
            return self.get_response(request)
        if request.method != 'POST' or not request.path_info.endswith(
                self.LOGIN_PATH_SUFFIX):
            return self.get_response(request)

        max_failures = int(getattr(settings, 'ADMIN_LOGIN_MAX_FAILURES', 10))
        window = int(getattr(settings, 'ADMIN_LOGIN_WINDOW', 900))
        delay_after = int(getattr(settings, 'ADMIN_LOGIN_DELAY_AFTER', 5))
        delay_step = float(getattr(settings, 'ADMIN_LOGIN_DELAY_STEP', 0.5))
        delay_max = float(getattr(settings, 'ADMIN_LOGIN_DELAY_MAX', 3.0))

        ip, _ = get_client_ip(request)
        key = admin_login_cache_key(ip)
        state = cache.get(key) or {}
        failures = int(state.get('n') or 0)

        if failures >= max_failures:
            response = HttpResponse(
                _ADMIN_LOGIN_LOCKED_BODY,
                status=429,
                content_type='text/html; charset=utf-8',
            )
            response['Retry-After'] = str(_admin_login_retry_after(state, window))
            return response

        if failures >= delay_after:
            time.sleep(min(delay_max, delay_step * (failures - delay_after + 1)))

        response = self.get_response(request)

        # 302 = LoginView accepted the credentials (or bounced an already
        # authenticated user); 200 = the form was re-rendered with an error.
        # A 403 (CSRF) is not a credential attempt and neither increments nor
        # clears the counter — a CSRF-spammer gets no cheaper channel, but also
        # cannot lock a real admin out by replaying garbage.
        if response.status_code == 302:
            cache.delete(key)
        elif response.status_code == 200:
            cache.set(key, {'n': failures + 1, 'ts': time.time()}, window)
        return response
