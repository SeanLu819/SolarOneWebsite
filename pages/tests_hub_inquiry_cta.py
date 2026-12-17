"""Direct inquiry CTA on the two sports hubs (2026-12-17).

``/stadium-lighting/`` and ``/projects/football/`` listed product cards and
delivered-venue cards but offered no way to ask for a quote: every /contact/
link on the render came from global chrome. Both pages now share one block at
the end of the evidence chain, and its href reuses the product page's existing
prefill machinery (``product`` / ``product_name`` / ``ref=sample``) so the
visitor arrives at a form that already names the recommended luminaire.

``/projects/tennis/`` renders the same template but is deliberately out of
scope here: it passes no inquiry context, so the block must not appear.

Every assertion is on rendered output, never template source — see
``tests_readtext_baseline``.
"""
import re
from urllib.parse import parse_qs, urlparse

from django.test import TestCase

STADIUM = '/stadium-lighting/'
FOOTBALL = '/projects/football/'
TENNIS = '/projects/tennis/'
CTA_MARKER = 'class="stadium-quote-cta"'

EXPECTED_LABELS = {
    'fr': 'Demander une proposition d’éclairage',
    'es': 'Solicitar una propuesta de iluminación',
    'de': 'Beleuchtungskonzept anfragen',
    'ru': 'Запросить проект освещения',
    'ar': 'اطلب عرضًا للإضاءة',
}


class HubInquiryCtaTests(TestCase):
    def _get(self, path):
        return self.client.get(path, HTTP_HOST='localhost')

    @staticmethod
    def _cta_href(html):
        match = re.search(
            r'<div class="stadium-quote-cta">\s*<a href="([^"]+)"', html)
        if match is None:
            raise AssertionError('stadium-quote-cta block not rendered')
        return match.group(1).replace('&amp;', '&')

    def _assert_prefilled(self, html, product):
        href = self._cta_href(html)
        parsed = urlparse(href)
        self.assertEqual(parsed.path, '/contact/')
        params = parse_qs(parsed.query)
        self.assertEqual(params.get('product'), [product])
        self.assertEqual(params.get('product_name'), [product.upper()])
        self.assertEqual(params.get('ref'), ['sample'])

    def test_stadium_hub_has_a_prefilled_quote_link(self):
        resp = self._get(STADIUM)
        self.assertEqual(200, resp.status_code)
        html = resp.content.decode()
        self.assertIn(CTA_MARKER, html)
        self.assertIn('Request a Lighting Proposal', html)
        self._assert_prefilled(html, 'vsp-xxxxw-12m-yp')

    def test_football_hub_has_a_prefilled_quote_link(self):
        resp = self._get(FOOTBALL)
        self.assertEqual(200, resp.status_code)
        html = resp.content.decode()
        self.assertIn(CTA_MARKER, html)
        self.assertIn('Request a Lighting Proposal', html)
        self._assert_prefilled(html, 'vsp-xxxxw-9m-yp')

    def test_tennis_hub_stays_without_the_block(self):
        resp = self._get(TENNIS)
        self.assertEqual(200, resp.status_code)
        self.assertNotIn(CTA_MARKER, resp.content.decode())

    def test_the_link_lands_on_a_prefilled_contact_form(self):
        html = self._get(STADIUM).content.decode()
        resp = self.client.get(self._cta_href(html), HTTP_HOST='localhost')
        self.assertEqual(200, resp.status_code)
        landing = resp.content.decode()
        self.assertIn('Request a Product Sample', landing)
        self.assertIn('name="product_name" value="VSP-XXXXW-12M-YP"', landing)
        self.assertIn('id="formProduct" value="VSP-XXXXW-12M-YP"', landing)

    def test_cta_sits_after_the_venues_and_before_the_faq(self):
        for path in (STADIUM, FOOTBALL):
            with self.subTest(path=path):
                html = self._get(path).content.decode()
                venues = html.index('stadium-venues-grid')
                cta = html.index(CTA_MARKER)
                faq = html.index('stadium-faq')
                self.assertLess(venues, cta)
                self.assertLess(cta, faq)

    def test_each_locale_renders_its_own_label_and_contact_url(self):
        for lang, label in EXPECTED_LABELS.items():
            with self.subTest(lang=lang):
                resp = self._get('/%s%s' % (lang, STADIUM))
                self.assertEqual(200, resp.status_code)
                html = resp.content.decode()
                self.assertIn(CTA_MARKER, html)
                self.assertIn(label, html)
                href = self._cta_href(html)
                self.assertTrue(
                    urlparse(href).path.startswith('/%s/contact/' % lang),
                    '%s CTA must stay inside the locale: %s' % (lang, href))
