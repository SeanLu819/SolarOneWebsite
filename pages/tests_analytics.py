"""
B0 / D3 + GA4 Consent Mode v2 — analytics & conversion-event guard tests.

These verify the analytics foundation without a real GA4 property:
- Consent Mode v2: all four signals default to denied, and the default is in
  the dataLayer BEFORE the gtag.js loader (otherwise the tag can set cookies on
  the first hit); an explicit "Accept All" updates them to granted, "Reject"
  (and Escape) keeps them denied; a stored acceptance is replayed in the head.
- the four conversion event types (contact_submit_success /
  contact_submit_failure / product_cta_click / contact_channel_click /
  pdf_download) are wired via data-* hooks + one delegated listener;
- the success event renders only after the SERVER confirmed delivery;
- event parameters carry no PII (no e-mail / phone / message field names);
- GA4 / GSC tags render only when their env vars are set (no third-party
  request otherwise).

Run:  E:/Python/python3/python.exe manage.py test pages.tests_analytics
"""

from unittest.mock import patch

from django.core.cache import cache
from django.test import Client, TestCase, override_settings
from django.urls import reverse

BASE_HOST = 'localhost'
GTAG_JS_URL = 'https://www.googletagmanager.com/gtag/js'


def _get(path, client=None):
    client = client or Client()
    return client.get(path, HTTP_HOST=BASE_HOST).content.decode('utf-8')


def _client_with_consent_cookie(value):
    client = Client()
    client.cookies['cookie_consent_accepted'] = value
    return client


class ConsentModeTests(TestCase):
    """Consent Mode v2 ordering and state transitions."""

    SIGNALS = ('ad_storage', 'ad_user_data', 'ad_personalization',
               'analytics_storage')

    @override_settings(GA4_MEASUREMENT_ID='G-TEST123456')
    def test_consent_default_denies_every_signal_before_gtag_js(self):
        html = _get('/')
        self.assertIn("gtag('consent', 'default'", html)
        for signal in self.SIGNALS:
            self.assertIn("'%s': 'denied'" % signal, html,
                          '%s 的默认值不是 denied' % signal)
        # The whole point of the block: it must run before the library loads.
        self.assertLess(
            html.index("gtag('consent', 'default'"),
            html.index(GTAG_JS_URL),
            'consent 默认值出现在 gtag.js 之后 —— 首次命中仍可能写 cookie',
        )

    @override_settings(GA4_MEASUREMENT_ID='G-TEST123456')
    def test_accept_grants_and_reject_keeps_denied(self):
        html = _get('/')
        # The banner handler must exist and derive the state from the choice.
        self.assertIn("gtag('consent', 'update'", html)
        self.assertIn("value === 'accepted' ? 'granted' : 'denied'", html)
        # Escape must keep recording "rejected", never "accepted" (see
        # CookieBannerA11yTests) — so it can never grant.
        banner_js = html.split("var banner = document.getElementById('cookie-banner')", 1)[1]
        esc_block = banner_js.split("e.key === 'Escape'", 1)[1][:220]
        self.assertNotIn("finish('accepted')", esc_block)

    @override_settings(GA4_MEASUREMENT_ID='G-TEST123456')
    def test_stored_acceptance_is_replayed_before_gtag_js(self):
        html = _get('/', client=_client_with_consent_cookie('accepted'))
        default_at = html.index("gtag('consent', 'default'")
        update_at = html.index("gtag('consent', 'update'")
        gtag_at = html.index(GTAG_JS_URL)
        self.assertLess(default_at, update_at,
                        'update 必须先有 default 作为基线')
        self.assertLess(update_at, gtag_at,
                        '已同意访客的 update 必须也早于 gtag.js 加载')
        self.assertIn("'analytics_storage': 'granted'", html)

    @override_settings(GA4_MEASUREMENT_ID='G-TEST123456')
    def test_stored_rejection_never_grants(self):
        html = _get('/', client=_client_with_consent_cookie('rejected'))
        head = html[:html.index(GTAG_JS_URL)]
        self.assertIn("gtag('consent', 'default'", head)
        self.assertNotIn("gtag('consent', 'update'", head,
                         '已拒绝访客的 head 里不应出现 grant update')
        self.assertNotIn("'analytics_storage': 'granted'", head)
        # A rejected visitor does not see the banner script at all.
        self.assertNotIn('cookie-banner', html)


class ConversionEventTests(TestCase):
    """The four conversion event types are wired and safe to degrade."""

    def test_home_renders_event_handlers_and_safe_guard(self):
        html = _get('/')
        # Delegated listener covers contact channels + product CTA + PDFs ...
        for name in ('contact_channel_click', 'product_cta_click', 'pdf_download'):
            self.assertIn(name, html, '%s 事件没有接上' % name)
        # ... and the product-page exposure hook is referenced.
        self.assertIn('quote_view', html)
        # Critical: every gtag call is guarded so it never throws when GA4 is off.
        self.assertIn("typeof window.gtag === 'function'", html)
        self.assertIn('function gaTrack', html)
        # data-* hooks (not scattered inline JS) are what templates carry.
        self.assertIn('data-ga-product-slug', html)
        self.assertIn('data-ga-cta', html)

    def test_product_detail_has_quote_view_hook(self):
        # A `detail` layout product — asserting against the JS selector text in
        # base.html would make this pass on any page (vacuous guard).
        html = _get(reverse('product_detail', args=['fl6m']))
        self.assertIn('data-ga-event="quote_view"', html)

    def test_product_detail_cta_carries_slug_and_position(self):
        # fl6m is a `detail` layout product (m-series renders the overview
        # template, which has no request-sample CTA block).
        html = _get(reverse('product_detail', args=['fl6m']))
        self.assertIn('data-ga-product-slug="fl6m"', html)
        self.assertIn('data-ga-cta="request_sample"', html)
        self.assertIn('data-ga-cta-position="product_detail_cta_block"', html)

    def test_success_event_absent_on_get(self):
        # A plain GET of the contact page must NOT contain the success event.
        html = _get(reverse('contact'))
        self.assertNotIn('contact_submit_success', html)

    def test_success_event_not_fired_by_the_submit_click(self):
        """The click handler may only show a loading state — success is server-side."""
        html = _get(reverse('contact'))
        submit_js = html.split("var form = document.getElementById('contactForm')", 1)[1]
        submit_js = submit_js.split('// ============ SMOOTH SCROLL', 1)[0]
        self.assertNotIn('contact_submit_success', submit_js,
                         '成功事件不得由前端点击触发（必须等服务端确认）')
        self.assertNotIn("gtag('event'", submit_js)

    def test_success_event_fires_after_server_confirmation(self):
        cache.clear()  # reset the per-IP rate limiter for a deterministic POST
        resp = Client().post(
            reverse('contact'),
            {
                'name': 'Test Buyer',
                'email': 'buyer@example.com',
                'message': 'Please send a quote for stadium lighting.',
                # honeypot left empty on purpose
            },
            HTTP_HOST=BASE_HOST,
        )
        html = resp.content.decode('utf-8')
        self.assertIn('contact_submit_success', html)
        self.assertNotIn('contact_submit_failure', html)
        # The event must still be guarded (no GA4 in test settings).
        self.assertIn("typeof window.gtag === 'function'", html)

    def test_validation_failure_reports_enum_without_user_values(self):
        cache.clear()
        resp = Client().post(
            reverse('contact'),
            {'name': 'PII Name', 'email': 'pii.buyer@example.com', 'message': ''},
            HTTP_HOST=BASE_HOST,
        )
        html = resp.content.decode('utf-8')
        self.assertIn('contact_submit_failure', html)
        self.assertIn("failure_type: 'validation'", html)
        self.assertNotIn('contact_submit_success', html)
        # Neither the address nor the typed name may travel in an event.
        self.assertNotIn('pii.buyer@example.com', html)
        self.assertNotIn('PII Name', html)

    @override_settings(CONTACT_RATE_LIMIT=0)
    def test_rate_limited_failure_type(self):
        cache.clear()
        resp = Client().post(
            reverse('contact'),
            {'name': 'Jane', 'email': 'jane@example.com', 'message': 'Quote please.'},
            HTTP_HOST=BASE_HOST,
        )
        html = resp.content.decode('utf-8')
        self.assertIn('contact_submit_failure', html)
        self.assertIn("failure_type: 'rate_limited'", html)
        self.assertNotIn('contact_submit_success', html)

    @override_settings(
        IS_RUNTIME=True,
        CONTACT_NOTIFY_EMAIL='sales@solaronelighting.com',
        EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
    )
    def test_delivery_failure_type(self):
        cache.clear()
        with patch('django.core.mail.send_mail', side_effect=Exception('smtp down')):
            resp = Client().post(
                reverse('contact'),
                {'name': 'Jane', 'email': 'jane@example.com',
                 'message': 'Please quote 20 sets.'},
                HTTP_HOST=BASE_HOST,
            )
        html = resp.content.decode('utf-8')
        self.assertIn('contact_submit_failure', html)
        self.assertIn("failure_type: 'delivery'", html)
        self.assertNotIn('contact_submit_success', html)

    def test_event_parameters_carry_no_pii_field_names(self):
        html = _get('/')
        block = html.split('function gaTrack', 1)[1].split('})();', 1)[0].lower()
        # No parameter keys named after user input ...
        for key in ('email:', 'phone:', 'message:', 'user_name:'):
            self.assertNotIn(key, block, '事件参数出现了 PII 字段名 %r' % key)
        # ... and the block never reads form values at all.
        for symbol in ('getelementbyid', '.value', 'formemail', 'formphone',
                       'formmessage'):
            self.assertNotIn(symbol, block,
                             '事件脚本不得读取表单值（%r）' % symbol)

    def test_ga4_absent_when_not_configured(self):
        html = _get('/')
        self.assertNotIn('googletagmanager.com/gtag/js', html)
        self.assertNotIn('google-site-verification', html)
        # No GA4 => no consent default in the head either. (The banner script
        # may still carry a guarded update call; the default is what must not
        # render without a measurement id.)
        self.assertNotIn("gtag('consent', 'default'", html)


class AnalyticsTagRenderingTests(TestCase):
    """GA4 / GSC tags render only when their env vars are set (no third-party
    request otherwise — the safe-by-default behavior of the head block)."""

    @override_settings(
        GA4_MEASUREMENT_ID='G-TEST123456',
        GSC_VERIFICATION_CODE='test-gsc-verification-code',
    )
    def test_ga4_and_gsc_present_when_configured(self):
        html = _get('/')
        self.assertIn('gtag/js?id=G-TEST123456', html)
        self.assertIn('google-site-verification', html)
        self.assertIn('test-gsc-verification-code', html)

    @override_settings(GA4_MEASUREMENT_ID='G-TEST123456', GSC_VERIFICATION_CODE='')
    def test_gsc_meta_absent_without_code(self):
        html = _get('/')
        self.assertIn('gtag/js?id=G-TEST123456', html)
        self.assertNotIn('google-site-verification', html)
