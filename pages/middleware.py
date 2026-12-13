import secrets

from django.conf import settings
from django.http import HttpResponsePermanentRedirect


class ContentSecurityPolicyMiddleware:
    """Emit a per-request Content-Security-Policy header (v1.5.9, E1; nonce v1.6.2).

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
        if 'Content-Security-Policy' in response:
            return response
        if request.path.startswith('/admin/'):
            response['Content-Security-Policy'] = self._ADMIN_POLICY
        elif self._policy:
            response['Content-Security-Policy'] = self._policy.replace('__NONCE__', nonce)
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
