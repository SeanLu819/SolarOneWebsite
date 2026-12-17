"""Guard: the Organization PostalAddress mirrors the /contact/ address.

2026-12-17: the JSON-LD used to carry only ``addressLocality: Beijing`` and
``addressCountry: China`` (derived from the short ``contact_address`` field),
while ``/contact/`` published the full Shunyi plant. The About page's second
"what to check before you order" card tells a first-time buyer to match the
registered address, so the graph now carries the complete PostalAddress.

The English address on ``/contact/`` is the single source of truth; its parts
live on ``SiteConfig.HEADQUARTERS_*``. This module pins the two together — if
either side is edited alone, the site would describe two different factories
and the guard fails instead.

Also checked here (same entity, different fields): the USCC ``identifier``
matches the code printed on the About card, and ``contactPoint`` matches the
e-mail / WhatsApp channels the contact page publishes.
"""
import html as html_lib
import json
import re

from django.test import TestCase

#: The English headquarters line rendered by /contact/. Kept literal on
#: purpose: an address is a product decision, not something to derive from the
#: template (the six localized labels are pinned by tests_contact_address).
EN_ADDRESS = ('No. 7 Jinyi Street, Jinma Industrial Park, Gaoliying Town, '
              'Shunyi District, Beijing 101300, China')
EN_STREET = ('No. 7 Jinyi Street, Jinma Industrial Park, Gaoliying Town, '
             'Shunyi District')

#: schema.org wants the ISO code; the contact page spells the country out.
COUNTRY_CODE_TO_NAME = {'CN': 'China'}

USCC = '91110116663729775X'

LD_RE = re.compile(
    r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>', re.S)


class OrganizationAddressTests(TestCase):
    #: The graph is emitted by base.html on every page; sample the pages that
    #: name the entity (bar / bare English, and one localized build).
    PATHS = ('/', '/about/', '/contact/', '/fr/about/')

    def _html(self, path):
        resp = self.client.get(path, HTTP_HOST='localhost')
        self.assertEqual(200, resp.status_code, path)
        return html_lib.unescape(resp.content.decode('utf-8'))

    def _organization(self, path):
        for raw in LD_RE.findall(self._html(path)):
            data = json.loads(raw)
            for block in (data if isinstance(data, list) else [data]):
                if block.get('@type') == 'Organization':
                    return block
        self.fail('%s: no Organization JSON-LD block' % path)

    def test_contact_page_publishes_the_english_address(self):
        """No vacuous pass: the string the graph is compared against exists."""
        self.assertIn(EN_ADDRESS, self._html('/contact/'))

    def test_postal_address_is_complete_on_every_sampled_page(self):
        for path in self.PATHS:
            with self.subTest(path=path):
                address = self._organization(path).get('address') or {}
                self.assertEqual('PostalAddress', address.get('@type'))
                self.assertEqual(EN_STREET, address.get('streetAddress'))
                self.assertEqual('Beijing', address.get('addressLocality'))
                self.assertEqual('Beijing', address.get('addressRegion'))
                self.assertEqual('101300', address.get('postalCode'))
                self.assertEqual('CN', address.get('addressCountry'))

    def test_graph_address_recomposes_into_the_contact_line(self):
        """street + locality + postalCode + country name == /contact/ copy."""
        address = self._organization('/about/')['address']
        rebuilt = '%s, %s %s, %s' % (
            address['streetAddress'],
            address['addressLocality'],
            address['postalCode'],
            COUNTRY_CODE_TO_NAME[address['addressCountry']],
        )
        self.assertEqual(EN_ADDRESS, rebuilt)

    def test_street_does_not_repeat_city_postal_code_or_country(self):
        street = self._organization('/about/')['address']['streetAddress']
        self.assertNotIn('Beijing', street)
        self.assertNotIn('101300', street)
        self.assertNotIn('China', street)
        self.assertNotIn(' CN', street)

    def test_uscc_identifier_matches_the_about_card(self):
        """The About card quotes the USCC; the independent identifier field
        must carry the same value (it is not folded into the address)."""
        identifier = self._organization('/about/').get('identifier') or {}
        self.assertEqual('PropertyValue', identifier.get('@type'))
        self.assertEqual('USCC', identifier.get('name'))
        self.assertEqual(USCC, identifier.get('value'))
        self.assertIn('USCC %s' % USCC, self._html('/about/'))

    def test_contact_point_matches_the_contact_page_channels(self):
        page = self._html('/contact/')
        point = self._organization('/contact/').get('contactPoint') or {}
        self.assertIn('mailto:%s' % point.get('email'), page)
        digits = re.sub(r'\D', '', point.get('phone') or '')
        self.assertTrue(digits, 'contactPoint.phone is empty')
        self.assertIn('wa.me/%s' % digits, page,
                      'contactPoint.phone is not the number the contact page '
                      'publishes as WhatsApp')
