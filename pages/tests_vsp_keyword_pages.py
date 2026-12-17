"""First-wave #2 — the two VSP pages take the ``led stadium lights`` query.

Content contract for ``/products/vsp-xxxxw-9m-yp/`` and
``/products/vsp-xxxxw-12m-yp/`` (2026-12-17):

* the <title> carries the **plural** head phrase through the existing
  ``get_seo_override`` mechanism — the title formula and
  ``CATEGORY_KEYWORD['SPORTS_LIGHTING']`` stay singular, so the plural only
  exists on these two transaction pages;
* the meta description is the three-part pitch (who it is for / what it fixes /
  what is delivered) inside the 160-char SERP budget and still carries the
  UL + DLC claim;
* the sports FAQ gains two project-anchored entries (4200 W pole coverage and
  the 9M-vs-12M choice), visible and in the FAQPage JSON-LD;
* the Application Cases block is unchanged — the existing
  ``tests_related_links.ApplicationCaseSeedPicksTests`` owns that contract and
  is left untouched.

Every expected string is written out literally (iron law 4b). Deriving it from
the seed would let a deletion stay green.
"""
import html
import json
import re

from django.test import TestCase

from pages.utils import CATEGORY_KEYWORD, MAX_SEO_DESCRIPTION_LEN, MAX_SEO_TITLE_LEN
from pages.views.utils import _DictProduct, _load_seed

PATHS = {
    'vsp-xxxxw-9m-yp': '/products/vsp-xxxxw-9m-yp/',
    'vsp-xxxxw-12m-yp': '/products/vsp-xxxxw-12m-yp/',
}

EXPECTED_TITLES = {
    'vsp-xxxxw-9m-yp': 'LED Stadium Lights VSP-4200W-9M-YP | SolarOne',
    'vsp-xxxxw-12m-yp': 'LED Stadium Lights VSP-4200W-12M-YP | SolarOne',
}

EXPECTED_MODELS = {
    'vsp-xxxxw-9m-yp': 'VSP-4200W-9M-YP',
    'vsp-xxxxw-12m-yp': 'VSP-4200W-12M-YP',
}

#: The two questions appended to ``_SPORTS_FAQ``.
NEW_QUESTIONS = (
    'How much area does one 4200 W LED stadium light pole cover?',
    'Should I choose the 9M or the 12M VSP LED stadium light?',
)

#: Facts the answers must carry: one from each project the two pages show.
ANCHOR_FACTS = (
    '2,200 lux',
    '160,000 sqm',
    '20,000-seat',
    '3,200 lux',
    'U0 0.90',
    '250 m',
    '40 m',
)

JSONLD_RE = re.compile(
    r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>',
    re.DOTALL | re.IGNORECASE,
)
TITLE_RE = re.compile(r'<title>(.*?)</title>', re.DOTALL)
META_RE = re.compile(r'<meta name="description" content="([^"]*)"')


class VspTitleOverrideTests(TestCase):
    """Plural title through ``get_seo_override``; formula stays singular."""

    def test_seed_titles_are_the_plural_override(self):
        by_slug = {p['slug']: p for p in _load_seed()['products']}
        for slug, expected in EXPECTED_TITLES.items():
            with self.subTest(slug=slug):
                self.assertIn(slug, by_slug, f'seed 里没有产品 {slug}')
                self.assertEqual(_DictProduct(by_slug[slug]).seo_title('en'),
                                 expected)

    def test_plural_is_an_override_not_a_formula_change(self):
        # The category phrase still drives every non-overridden sports page.
        self.assertEqual(CATEGORY_KEYWORD['SPORTS_LIGHTING'], 'LED Stadium Light')
        synthetic = _DictProduct({
            'slug': 'future-sports-product',
            'name': 'Future Sports Product',
            'category': 'SPORTS_LIGHTING',
            'model_number': 'FS-1',
        })
        self.assertTrue(synthetic.seo_title('en').startswith('LED Stadium Light '),
                        synthetic.seo_title('en'))

    def test_rendered_titles_fit_the_serp_budget(self):
        for slug, path in PATHS.items():
            with self.subTest(slug=slug):
                response = self.client.get(path, HTTP_HOST='localhost')
                self.assertEqual(response.status_code, 200)
                title = html.unescape(
                    TITLE_RE.search(response.content.decode('utf-8')).group(1))
                self.assertEqual(title.strip(), EXPECTED_TITLES[slug])
                self.assertLessEqual(len(title), MAX_SEO_TITLE_LEN)
                self.assertIn(EXPECTED_MODELS[slug], title)

    def test_non_english_titles_keep_the_model_number(self):
        for lang in ('fr', 'de', 'ar'):
            for slug, path in PATHS.items():
                with self.subTest(lang=lang, slug=slug):
                    response = self.client.get(
                        f'/{lang}{path}', HTTP_HOST='localhost')
                    self.assertEqual(response.status_code, 200)
                    title = html.unescape(
                        TITLE_RE.search(response.content.decode('utf-8')).group(1))
                    self.assertIn(EXPECTED_MODELS[slug], title)


class VspMetaDescriptionTests(TestCase):
    """Three-part description, inside the SERP budget, certification kept."""

    def _description(self, path):
        response = self.client.get(path, HTTP_HOST='localhost')
        self.assertEqual(response.status_code, 200)
        match = META_RE.search(response.content.decode('utf-8'))
        self.assertIsNotNone(match, f'{path}: no meta description rendered')
        return html.unescape(match.group(1))

    def test_description_is_three_segments_and_within_budget(self):
        for slug, path in PATHS.items():
            with self.subTest(slug=slug):
                desc = self._description(path)
                self.assertLessEqual(len(desc), MAX_SEO_DESCRIPTION_LEN,
                                     f'{slug}: {len(desc)} chars -> {desc!r}')
                # Segment 1: who should choose it. 2: what it solves.
                # 3: what is delivered.
                self.assertIn('for televised venues', desc)
                self.assertIn('flicker-free HDTV', desc)
                self.assertIn('DIALux', desc)
                self.assertIn('48-hour proposal', desc)
                self.assertEqual(desc.count('.'), 3,
                                 f'{slug}: expected three sentences -> {desc!r}')

    def test_description_keeps_the_ul_dlc_claim(self):
        for slug, path in PATHS.items():
            with self.subTest(slug=slug):
                self.assertIn('UL Listed, DLC Standard', self._description(path))

    def test_descriptions_are_unique_across_the_two_pages(self):
        texts = [self._description(path) for path in PATHS.values()]
        self.assertEqual(len(texts), len(set(texts)))


class VspBodyDescriptionTests(TestCase):
    """The visible ``description`` field is the same three-part pitch."""

    DESC_RE = re.compile(r'class="detail-desc">(.*?)</div>', re.DOTALL)
    PARA_RE = re.compile(r'<p>(.*?)</p>', re.DOTALL)

    def _paragraphs(self, path):
        response = self.client.get(path, HTTP_HOST='localhost')
        self.assertEqual(response.status_code, 200)
        match = self.DESC_RE.search(response.content.decode('utf-8'))
        self.assertIsNotNone(match, f'{path}: no detail-desc block rendered')
        return [html.unescape(p) for p in self.PARA_RE.findall(match.group(1))]

    def test_rendered_body_copy_is_three_paragraphs(self):
        for slug, path in PATHS.items():
            with self.subTest(slug=slug):
                paragraphs = self._paragraphs(path)
                self.assertEqual(len(paragraphs), 3,
                                 f'{slug}: expected three <p>, got {len(paragraphs)}')
                joined = ' '.join(paragraphs)
                self.assertIn('broadcast-grade', joined)
                self.assertIn('flicker', joined)
                self.assertIn('DIALux', joined)
                self.assertIn('structural design', joined)
                self.assertIn('48 hours', joined)

    def test_body_copy_cites_the_real_project_numbers(self):
        anchors = {
            'vsp-xxxxw-9m-yp': ('2,200 lux', '160,000 sqm', '20,000-seat'),
            'vsp-xxxxw-12m-yp': ('3,200 lux', '40 m', '250 m'),
        }
        for slug, path in PATHS.items():
            joined = ' '.join(self._paragraphs(path))
            with self.subTest(slug=slug):
                for fact in anchors[slug]:
                    self.assertIn(fact, joined,
                                  f'{slug}: body copy lost the anchor {fact!r}')

    def test_stored_body_copy_stays_inside_the_word_budget(self):
        by_slug = {p['slug']: p for p in _load_seed()['products']}
        for slug in PATHS:
            words = len((by_slug[slug].get('description') or '').split())
            with self.subTest(slug=slug):
                self.assertGreaterEqual(words, 40)
                self.assertLessEqual(words, 160)

    def test_french_page_renders_the_translated_body_copy(self):
        response = self.client.get(
            '/fr/products/vsp-xxxxw-9m-yp/', HTTP_HOST='localhost')
        self.assertEqual(response.status_code, 200)
        body = html.unescape(response.content.decode('utf-8'))
        self.assertIn('Choisissez le VSP-XXXXW-9M-YP', body)
        self.assertNotIn('Choose the VSP-XXXXW-9M-YP', body)


class VspFaqTests(TestCase):
    """Two project-anchored questions, visible and in FAQPage JSON-LD."""

    @staticmethod
    def _faq_page(response):
        body = response.content.decode('utf-8')
        blobs = []
        for raw in JSONLD_RE.findall(body):
            try:
                obj = json.loads(raw)
            except ValueError:
                continue
            if obj.get('@type') == 'FAQPage':
                blobs.append(obj)
        return body, blobs

    def test_both_pages_render_eight_entries_with_the_new_questions(self):
        for slug, path in PATHS.items():
            with self.subTest(slug=slug):
                response = self.client.get(path, HTTP_HOST='localhost')
                self.assertEqual(response.status_code, 200)
                body, blobs = self._faq_page(response)
                self.assertEqual(len(blobs), 1, f'{slug}: missing FAQPage block')
                questions = [item.get('name', '')
                             for item in blobs[0].get('mainEntity', [])]
                self.assertEqual(len(questions), 8)
                for question in NEW_QUESTIONS:
                    self.assertIn(question, questions,
                                  f'{slug}: {question!r} missing from JSON-LD')
                    self.assertIn(question, body,
                                  f'{slug}: {question!r} missing from the visible FAQ')
                self.assertEqual(body.count('<details'), 8)

    def test_answers_cite_the_real_project_numbers(self):
        for slug, path in PATHS.items():
            with self.subTest(slug=slug):
                response = self.client.get(path, HTTP_HOST='localhost')
                _, blobs = self._faq_page(response)
                answers = ' '.join(
                    item.get('acceptedAnswer', {}).get('text', '')
                    for item in blobs[0].get('mainEntity', []))
                for fact in ANCHOR_FACTS:
                    self.assertIn(fact, answers,
                                  f'{slug}: FAQ answer lost the project anchor '
                                  f'{fact!r}')

    def test_new_questions_are_translated_not_english_on_a_french_page(self):
        """Catalog coverage is asserted elsewhere; this is the render probe."""
        response = self.client.get(
            '/fr/products/vsp-xxxxw-9m-yp/', HTTP_HOST='localhost')
        self.assertEqual(response.status_code, 200)
        body = html.unescape(response.content.decode('utf-8'))
        self.assertIn("Quelle surface couvre un mât équipé d'un projecteur LED "
                      'de stade 4200 W ?', body)
        for question in NEW_QUESTIONS:
            self.assertNotIn(question, body,
                             'English FAQ question leaked onto the French page')
