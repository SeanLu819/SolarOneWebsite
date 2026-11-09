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
from django.test import Client, SimpleTestCase, TestCase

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


class ContactAgentCompactLayoutTests(SimpleTestCase):
    """Pin the compact vertical rhythm of the Global Network cards.

    Before v1.10.43 every card was ~166px tall: a 100x100 logo frame plus
    32px padding top and bottom and a 24px grid gap. v1.10.43 trims the
    WHITESPACE ONLY -- 12px vertical padding per card, 16px grid gap,
    tighter H3/paragraph leading -- giving ~126px per card.

    The logo frame MUST stay the original 100x100 square and the ``<img>``
    the original 90x90: shrinking the logos (100x72 / 90x64) was explicitly
    rejected. This guard therefore pins the square as a hard requirement,
    not just an upper bound on height.

    These are source-level assertions on the inline styles (there is no
    stylesheet class to inspect). Expected counts are derived from the
    template's own ``agent-*.webp`` references, not hardcoded.
    """
    SECTION_MARKER = '<!-- ============ AGENTS ============ -->'

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        text = TEMPLATE.read_text(encoding='utf-8')
        assert cls.SECTION_MARKER in text, 'AGENTS marker missing'
        cls.section = text.split(cls.SECTION_MARKER, 1)[1]
        cls.logos = LOGO_RE.findall(cls.section)

    def test_extractor_is_not_vacuous(self):
        self.assertGreaterEqual(len(self.logos), 4)

    def test_card_padding_and_grid_gap_are_compact(self):
        n = len(self.logos)
        self.assertEqual(self.section.count('padding: 12px 28px'), n)
        self.assertNotIn('padding: 32px 36px', self.section,
                         'cards regressed to the old 32px vertical padding')
        self.assertIn('<div style="display: grid; gap: 16px;">', self.section)
        self.assertNotIn('display: grid; gap: 24px;', self.section)

    def test_logo_frames_keep_the_original_square(self):
        """Shrinking the logo is NOT an acceptable way to shorten a card."""
        n = len(self.logos)
        self.assertEqual(
            self.section.count('width: 100px; height: 100px;'), n,
            'every logo frame must remain the original 100x100 square')
        self.assertEqual(
            self.section.count('width: 90px; height: 90px;'), n,
            'every logo img must remain the original 90x90 square')
        self.assertEqual(
            self.section.count('border-radius: 14px;'), n,
            'logo frame corners must stay at the original 14px radius')
        self.assertNotIn('height: 72px', self.section,
                         'logo frame was shortened again')
        self.assertNotIn('height: 64px', self.section,
                         'logo img was shortened again')

    def test_content_is_centered_and_text_leading_is_tight(self):
        n = len(self.logos)
        # ``align-items: center`` appears twice per card (the card wrapper
        # AND the logo frame), so scope the count to the wrapper carrying
        # the padding instead of counting the raw string.
        wrappers = re.findall(
            r'padding: 12px 28px;[^"]*?align-items: center;', self.section)
        self.assertEqual(len(wrappers), n)
        self.assertNotIn('align-items: flex-start', self.section)
        self.assertNotIn('line-height: 1.7;', self.section)
        self.assertEqual(self.section.count('margin-bottom: 4px;'), n)


class ContactPageWhitespaceTests(SimpleTestCase):
    """The hero ("Get In Touch / Contact Us") and section spacing stay tight.

    Bounds rather than exact literals, so a small future tweak does not make
    the guard brittle -- but reverting to the old 48px / 120px / 80px /
    120px whitespace goes red. ``padding-top`` also has a LOWER bound: the
    nav is ``position: fixed`` (~60px tall), so dropping it below 80px would
    hide the H1 behind the header.
    """
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.text = TEMPLATE.read_text(encoding='utf-8')

    def _px(self, pattern, label):
        m = re.search(pattern, self.text, re.S)
        self.assertIsNotNone(m, '%s: style anchor not found' % label)
        return int(m.group(1))

    def _pair(self, pattern, label):
        m = re.search(pattern, self.text, re.S)
        self.assertIsNotNone(m, '%s: style anchor not found' % label)
        return int(m.group(1)), int(m.group(2))

    def test_h1_to_content_gap_is_tight_and_branches_agree(self):
        h1 = self._px(
            r'<h1\b[^>]*margin-bottom:\s*(\d+)px;[^>]*>\{%\s*trans\s+"Contact Us"\s*%\}',
            'Contact Us H1')
        sample = self._px(
            r'<p\b[^>]*margin-bottom:\s*(\d+)px;\s*max-width:\s*640px;',
            'sample intro paragraph')
        self.assertLessEqual(h1, 28, 'H1 regressed to the old 48px gap')
        self.assertEqual(sample, h1,
                         'sample-request branch must use the same hero gap')

    def test_first_section_keeps_clearance_under_the_fixed_nav(self):
        top, bottom = self._pair(
            r'<section style="padding:\s*(\d+)px 0 (\d+)px;">',
            'first section')
        self.assertGreaterEqual(
            top, 80, 'padding-top must clear the ~60px fixed nav')
        self.assertLessEqual(top, 104, 'padding-top regressed to 120px')
        self.assertLessEqual(bottom, 48, 'padding-bottom regressed to 60px')

    def test_agents_section_and_heading_whitespace_are_tight(self):
        top, bottom = self._pair(
            r'<section style="padding:\s*(\d+)px 0 (\d+)px; border-top:',
            'AGENTS section')
        heading = self._px(
            r'<div class="reveal" style="margin-bottom:\s*(\d+)px;">',
            'AGENTS heading block')
        self.assertLessEqual(top, 64, 'AGENTS top padding regressed to 80px')
        self.assertLessEqual(bottom, 96, 'AGENTS bottom regressed to 120px')
        self.assertLessEqual(heading, 36,
                             'Global Network heading regressed to 48px gap')

    def test_hero_gap_is_not_swallowed_by_the_global_grid_margin(self):
        """The hero gap is a margin-COLLAPSE trap, not just an H1 margin.

        ``base.css`` gives ``.contact-grid`` ``margin-top: 48px`` (mobile),
        64px (>=768px) and 80px (>=1200px). That top margin collapses with
        the H1's ``margin-bottom`` and ``max()`` wins, so trimming only the
        H1 leaves the visible gap at 80px. The template already overrides
        ``grid-template-columns``/``gap`` inline; ``margin-top`` MUST be
        overridden there too. Measured in Chromium at 1440px: 80px -> 24px.
        """
        m = re.search(r'<div class="contact-grid" style="([^"]*)">',
                      self.text, re.S)
        self.assertIsNotNone(m, 'contact-grid inline style missing')
        inline = m.group(1)
        mt = re.search(r'margin-top:\s*(\d+)px', inline)
        self.assertIsNotNone(
            mt, 'contact-grid needs an inline margin-top override; the '
                'global 80px rule would otherwise win the margin collapse')
        self.assertLessEqual(int(mt.group(1)), 28,
                             'hero gap regressed to the old 80px whitespace')
        # Pin the assumption: if base.css stops declaring 80px, revisit
        # whether the inline override is still needed.
        css = (BASE / 'static' / 'css' / 'base.css').read_text(encoding='utf-8')
        self.assertIn('margin-top: 80px', css,
                      'base.css layout assumption changed -- re-measure')
