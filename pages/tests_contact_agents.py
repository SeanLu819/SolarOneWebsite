"""Guard: the ``/contact/`` "Global Network" agent cards (v1.10.42).

A fourth agent (Chile, Atom logo at ``Versalles 3014, Las Condes, Chile``)
joined USA / Germany / France. The cards are hard-coded markup in
``templates/contact.html`` -- no seed/DB involvement -- but a card is only
correct when FOUR things land together:

1. Every ``{% static 'images/agent-*.webp' %}`` reference in the template
   resolves to a real, metadata-free WebP on disk (a missing logo is a
   silent 404 in the card).
2. Every referenced logo is actually rendered on the page. The expected
   count is derived from the template source, never hardcoded (iron rule 7):
   adding or removing a card keeps the guard meaningful instead of stale.
3. "Chile Agent" is localized in all five non-English locales. The check is
   on RENDERED H3 text, compared against the product-decided translations --
   not a .po source scan and not an "ASCII ratio" heuristic (German/French
   would pass those while falling back to English). The street address is
   deliberately untranslated in every catalog, exactly like the three older
   agent addresses, so it is asserted verbatim.
4. ``/sitemap.xml`` still lists every agent logo on the contact URL. The
   collection image list in ``views_other._COLLECTION_PAGE_IMAGES`` is a
   separate literal; without this check it silently rots when a card is added.
"""
import re
import struct
from pathlib import Path

from django.conf import settings
from django.contrib.staticfiles import finders
from django.test import Client, TestCase

BASE = Path(settings.BASE_DIR)
TEMPLATE = BASE / 'templates' / 'contact.html'

LOGO_RE = re.compile(
    r"\{%\s*static\s+'images/(agent-[A-Za-z0-9_-]+\.webp)'\s*%\}")
H3_RE = re.compile(r'<h3\b[^>]*>(.*?)</h3>', re.S | re.I)
TAG_RE = re.compile(r'<[^>]+>')
URL_RE = re.compile(r'<url>(.*?)</url>', re.S)
LOC_RE = re.compile(r'<loc>(.*?)</loc>', re.S)
IMAGE_LOC_RE = re.compile(r'<image:loc>(.*?)</image:loc>', re.S)

#: Product decisions, written literally (same pattern as
#: ``tests_contact_address.EXPECTED``). An address is never translated.
CHILE_TITLE_EN = 'Chile Agent'
CHILE_ADDRESS = 'Versalles 3014, Las Condes, Chile'
LOCALIZED_TITLES = {
    'fr': 'Agent Chili',
    'es': 'Agente Chile',
    'de': 'Chile-Agent',
    'ru': 'Агент Чили',
    'ar': 'وكيل تشيلي',
}
#: English has no /en/ prefix; the other five do.
PATHS = {'en': '/contact/', 'fr': '/fr/contact/', 'es': '/es/contact/',
         'de': '/de/contact/', 'ru': '/ru/contact/', 'ar': '/ar/contact/'}


def _webp_chunks(data):
    """FourCC of every top-level RIFF chunk (WebP has no nested RIFF here)."""
    assert data[:4] == b'RIFF' and data[8:12] == b'WEBP', 'not a WebP file'
    out, off = [], 12
    while off + 8 <= len(data):
        cc = data[off:off + 4].decode('latin1')
        size = struct.unpack('<I', data[off + 4:off + 8])[0]
        out.append(cc)
        off += 8 + size + (size & 1)   # RIFF chunks are word-aligned
    return out


def _headings(html):
    return [' '.join(TAG_RE.sub('', m).split()) for m in H3_RE.findall(html)]


class ContactAgentCardTests(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.template = TEMPLATE.read_text(encoding='utf-8')
        cls.logos = LOGO_RE.findall(cls.template)

    def _get(self, lang):
        resp = Client().get(PATHS[lang], HTTP_HOST='localhost')
        self.assertEqual(resp.status_code, 200, '%s contact page' % lang)
        return resp.content.decode()

    # --- anti-vacuum --------------------------------------------------------
    def test_extractor_finds_the_agent_logos(self):
        """A template rewrite that breaks the regex must not make this green."""
        self.assertGreaterEqual(
            len(self.logos), 4,
            'only %d agent logos extracted -- guard would be vacuous'
            % len(self.logos))
        self.assertEqual(len(self.logos), len(set(self.logos)),
                         'duplicate agent logo references in the template')
        self.assertIn('agent-chile.webp', self.logos)

    # --- 1) the files really exist ------------------------------------------
    def test_every_referenced_logo_is_a_clean_webp_asset(self):
        self.assertTrue(self.logos, 'no logos extracted')
        for name in self.logos:
            with self.subTest(logo=name):
                rel = 'images/%s' % name
                self.assertIsNotNone(
                    finders.find(rel),
                    '%s is not resolvable by Django staticfiles' % rel)
                path = BASE / 'static' / rel
                self.assertTrue(path.is_file(), '%s missing on disk' % path)
                data = path.read_bytes()
                self.assertGreater(len(data), 100,
                                   '%s looks like an empty placeholder' % name)
                chunks = _webp_chunks(data)
                self.assertFalse(
                    {'EXIF', 'XMP ', 'ICCP'} & set(chunks),
                    '%s carries metadata chunks %s' % (name, chunks))

    # --- 2) every card is rendered ------------------------------------------
    def test_every_agent_logo_is_rendered_on_the_english_page(self):
        html = self._get('en')
        self.assertEqual(
            html.count('images/agent-'), len(self.logos),
            'rendered agent logo count != template reference count '
            '(a card is missing or duplicated at render time)')
        self.assertEqual(
            len(_headings(html)), len(self.logos),
            'agent H3 title count != template reference count')

    # --- 3) Chile card content + localization -------------------------------
    def test_chile_card_renders_logo_title_and_address(self):
        html = self._get('en')
        self.assertIn('images/agent-chile.webp', html)
        self.assertIn('alt="%s"' % CHILE_TITLE_EN, html)
        self.assertIn(CHILE_TITLE_EN, _headings(html))
        self.assertIn(CHILE_ADDRESS, html)

    def test_chile_title_is_localized_in_every_non_english_locale(self):
        for lang, expected in sorted(LOCALIZED_TITLES.items()):
            with self.subTest(lang=lang):
                html = self._get(lang)
                self.assertEqual(
                    html.count('images/agent-'), len(self.logos),
                    '%s page rendered no/fewer agent cards' % lang)
                titles = _headings(html)
                self.assertIn(
                    expected, titles,
                    '%s contact page does not render the localized Chile '
                    'title %r' % (lang, expected))
                self.assertNotIn(
                    CHILE_TITLE_EN, titles,
                    '%s fell back to the English Chile title' % lang)
                self.assertIn(
                    CHILE_ADDRESS, html,
                    '%s must keep the street address verbatim' % lang)

    # --- 4) sitemap stays in lockstep ---------------------------------------
    def test_contact_sitemap_lists_every_agent_logo(self):
        resp = Client().get('/sitemap.xml', HTTP_HOST='localhost')
        self.assertEqual(resp.status_code, 200)
        body = resp.content.decode()
        blocks = [b for b in URL_RE.findall(body)
                  if (m := LOC_RE.search(b)) and m.group(1).rstrip('/').endswith('/contact')]
        self.assertTrue(blocks, 'no /contact/ URL found in sitemap')
        for block in blocks:
            locs = IMAGE_LOC_RE.findall(block)
            self.assertTrue(locs, 'contact sitemap entry has no images')
            for name in self.logos:
                with self.subTest(logo=name, loc=LOC_RE.search(block).group(1)):
                    self.assertTrue(
                        any(name in loc for loc in locs),
                        '%s is on the page but missing from the contact '
                        'sitemap image list' % name)
