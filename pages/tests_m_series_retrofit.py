"""#16 (2026-12-18) — the "High-mast retrofit: 4 checks" section on the hub.

The M Series hub carried a description, specs, a sub-model selector and the
FAQ but no body copy: the four decisions a mast retrofit turns on were nowhere
on the page that sells the platform. Four things must stay true now that it
does:

* four checks render, in the published order, **only** on the M Series hub —
  three products share ``product_overview.html``, so the flag comes from the
  view (``HIGH_MAST_RETROFIT_SLUG``) and the other two hubs must stay clean;
* every figure in the copy is the published spec of a real model. The guard
  derives them from ``seed_data.json`` instead of restating them, so a spec
  edit fails here rather than ageing in silence;
* the case link points at an article that is actually published, and the
  inquiry CTA keeps the ``product`` / ``product_name`` / ``ref=sample``
  prefill contract the product pages already use;
* all six languages render translated copy and keep the figures intact.

Every assertion reads the rendered page (no template-source assertions), per
``tests_readtext_baseline``.
"""

import json
import re
from pathlib import Path

from django.conf import settings
from django.test import TestCase

BLOCK_START = '<div class="mast-retrofit">'
BLOCK_END = '<div class="detail-series-children">'

CHECK_RE = re.compile(
    r'<p class="section-body mast-retrofit-check"><strong>(.*?)</strong>')

#: The four checks, in the order the page prints them.
CHECKS = (
    'Pole-top load.',
    'Module count.',
    'Driver enclosure location.',
    'Maintenance access.',
)

#: Where the section sits: after the top grid, before the sub-model selector.
SELECTOR_HEADING = 'Models in this series'

#: The article the case link must reach.
CASE_SLUG = 'low-cct-high-cri-high-mast-led-retrofit'

#: One localized sample set per non-English locale (title + the four labels).
LOCALIZED = {
    'fr': (
        'Rénovation de mâts hauts : 4 vérifications',
        ('Charge en tête de mât.', 'Nombre de modules.',
         'Emplacement du coffret du pilote LED.', 'Accès pour la maintenance.'),
    ),
    'es': (
        'Renovación de mástil alto: 4 comprobaciones',
        ('Carga en la cabeza del mástil.', 'Número de módulos.',
         'Ubicación del compartimento del driver LED.',
         'Acceso para mantenimiento.'),
    ),
    'de': (
        'Hochmast-Retrofit: 4 Prüfpunkte',
        ('Kopflast am Mast.', 'Modulanzahl.',
         'Ort des LED-Treibergehäuses.', 'Zugang für die Wartung.'),
    ),
    'ru': (
        'Модернизация высоких мачт: 4 проверки',
        ('Нагрузка на вершину мачты.', 'Количество модулей.',
         'Расположение корпуса драйвера.', 'Доступ для обслуживания.'),
    ),
    'ar': (
        'تحديث أعمدة الإضاءة العالية: 4 فحوص',
        ('الحمل على رأس العمود.', 'عدد الوحدات.',
         'موضع علبة مشغّل LED.', 'الوصول للصيانة.'),
    ),
}

#: Figures the copy states, as digit runs (separators are locale-specific).
FIGURE_TOKENS = ('10400', '41600', '166400', '1280', '100000')


def _seed():
    with open(Path(settings.BASE_DIR) / 'seed_data.json', encoding='utf-8') as fh:
        return json.load(fh)


def _product(slug):
    for product in _seed()['products']:
        if product['slug'] == slug:
            return product
    raise AssertionError('%s missing from seed_data.json' % slug)


def _spec(product, label):
    for row in product.get('energy_data') or []:
        if row['label'] == label:
            return row['value']
    raise AssertionError('%s has no %r row' % (product['slug'], label))


class MastRetrofitChecksTests(TestCase):
    """The four checks, their scope, figures, case link and CTA."""

    def _body(self, path='/products/m-series/'):
        response = self.client.get(path, HTTP_HOST='localhost')
        self.assertEqual(response.status_code, 200, path)
        return response.content.decode()

    def _block(self, path='/products/m-series/'):
        body = self._body(path)
        start = body.find(BLOCK_START)
        self.assertGreater(start, 0, '%s: retrofit section missing' % path)
        end = body.find(BLOCK_END, start)
        self.assertGreater(end, start, '%s: section runs past the selector'
                           % path)
        return body[start:end]

    def test_the_hub_prints_the_four_checks_in_order(self):
        block = self._block()
        self.assertEqual(
            CHECK_RE.findall(block), list(CHECKS),
            'the four checks changed order, count or wording')
        self.assertEqual(
            len(re.findall(r'<h2 class="mast-retrofit-title">', block)), 1,
            'the section must open with exactly one h2')
        self.assertIn('High-mast retrofit: 4 checks', block)

    def test_the_section_sits_before_the_sub_model_selector(self):
        body = self._body()
        self.assertLess(body.find(BLOCK_START), body.find(SELECTOR_HEADING),
                        'the body copy ended up after the model selector')

    def test_only_the_m_series_hub_renders_the_section(self):
        """Three hubs share product_overview.html; the other two stay clean."""
        self.assertIn(BLOCK_START, self._body(),
                      'anti-vacuity: the hub must render the section')
        for path in ('/products/fl6m/', '/products/rt410-series/',
                     '/products/rgb-rgbw/', '/products/accessory/',
                     '/products/'):
            with self.subTest(path=path):
                self.assertNotIn(
                    BLOCK_START, self._body(path),
                    '%s: the M Series retrofit copy leaked onto another page'
                    % path)

    def test_the_load_and_output_figures_match_the_published_specs(self):
        """Derived from seed data, so a spec edit cannot leave stale copy."""
        block = self._block()
        first = _product('fl1m')
        last = _product('fl16m')

        def weight(product):
            return re.search(r'([\d.]+)\s*kgs',
                             _spec(product, 'Approximate Weight')).group(1)

        def epa(product):
            return re.search(
                r'([\d.]+)\s*\(sq',
                _spec(product, 'Effective Projected Area (EPA) at 90°')
            ).group(1)

        def lumens(product):
            raw = re.search(r'([\d,]+)\s*lm',
                            _spec(product, 'Lumen Output')).group(1)
            return '{:,}'.format(int(raw.replace(',', '')))

        expected = (
            '%s kg' % weight(first),
            '%s sq ft' % epa(first),
            '%s kg' % weight(last),
            '%s sq ft' % epa(last),
            '%s lm' % lumens(first),
            '%s lm' % lumens(last),
            '%s W' % first['power'].rstrip('W'),
            '%s W' % last['power'].rstrip('W'),
        )
        for figure in expected:
            with self.subTest(figure=figure):
                self.assertIn(figure, block,
                              'the copy no longer states the published %r'
                              % figure)

    def test_the_case_link_points_at_a_published_article(self):
        block = self._block()
        self.assertIn('href="/news/%s/"' % CASE_SLUG, block,
                      'the airport case link is missing or misrouted')
        article = [a for a in _seed()['news'] if a['slug'] == CASE_SLUG]
        self.assertTrue(article, 'the seeded article disappeared')
        self.assertTrue(article[0].get('is_published'),
                        'the copy links an unpublished article')
        self.assertIn('</html>', self._body('/news/%s/' % CASE_SLUG),
                      'the linked article does not render')

    def test_the_inquiry_cta_keeps_the_product_prefill(self):
        block = self._block()
        self.assertIn(
            'href="/contact/?product=fl6m&amp;product_name=FL6M&amp;ref=sample"',
            block, 'the CTA stopped using the product-prefill contract')
        form = self._body(
            '/contact/?product=fl6m&product_name=FL6M&ref=sample')
        self.assertIn('value="FL6M"', form,
                      'the contact form no longer receives the prefill')

    def test_no_box_word_in_the_new_copy(self):
        """Same copy policy as the seed guard: "enclosure", never "box"."""
        self.assertNotIn('box', self._block().lower())

    def test_every_locale_renders_translated_copy_and_keeps_the_figures(self):
        self.assertGreater(len(self._block()), 1200,
                           'anti-vacuity: the English block is suspiciously short')
        for lang, (title, labels) in LOCALIZED.items():
            with self.subTest(lang=lang):
                block = self._block('/%s/products/m-series/' % lang)
                self.assertIn(title, block,
                              '%s: section title falls back to English' % lang)
                self.assertEqual(
                    CHECK_RE.findall(block), list(labels),
                    '%s: the four check labels are not all translated' % lang)
                for label in CHECKS:
                    self.assertNotIn(label, block,
                                     '%s: English label %r leaked'
                                     % (lang, label))
                self.assertIn(CASE_SLUG, block,
                              '%s: the case link lost its target' % lang)
                # Figures survive translation: compare digit runs only, since
                # thousands separators are locale-specific (10.400 / 10 400).
                digits = re.sub(r'[.,\s\u00a0\u202f]', '', block)
                for token in FIGURE_TOKENS:
                    self.assertIn(token, digits,
                                  '%s: figure %s is missing from the copy'
                                  % (lang, token))
