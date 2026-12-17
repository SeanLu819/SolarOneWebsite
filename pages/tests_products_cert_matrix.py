"""The /products/ UL / DLC matrix (2026-12-18).

The matrix is a compliance statement, so two things must stay true:

* the positive rows are exactly the series whose every model is in
  ``pages.utils.UL_DLC_SLUGS`` — the site's only certification fact source;
* nothing outside that set is claimed, and no certificate number, FIFA, SASO
  or G-Mark appears (``llm.txt`` states the site does not hold them).

The series membership and the claimed labels below are written out literally:
deriving both sides from the implementation would make the assertions
unfalsifiable. The sidebar is allowed to change; this guard then has to be
updated on purpose.
"""

import re

from django.test import TestCase

from pages.utils import UL_DLC_SLUGS


#: Series label -> every model slug under it, as the sidebar groups them.
SERIES_MEMBERS = {
    'M Series': ('m-series', 'fl1m', 'fl4m', 'fl6m', 'fl9m', 'fl12m', 'fl16m'),
    'RT410FL-S': ('rt410-series',),
    'RGB / RGBW': ('rgb-rgbw', 'fl9m-rgbw', 'rt410-rgbw'),
    'Accessory': ('accessory', 'glare-shield-for-rt410', 'mseries-gs'),
    'VSP-XXXXW-9M-YP': ('vsp-xxxxw-9m-yp',),
    'VSP-XXXXW-12M-YP': ('vsp-xxxxw-12m-yp',),
    'RT590FL-S': ('rt590fl-s',),
    'RT390FL': ('rt390fl',),
    'RT220UB': ('rt220ub',),
    'RT420FS-S': ('rt420fs-s',),
    'RT400HB': ('rt400hb',),
    'RT500HB': ('rt500hb',),
    'RT600SL-T': ('rt600sl-t',),
    'RT820SL-T': ('rt820sl-t',),
}

#: The products decision: these four series hold both listings.
CLAIMED_SERIES = frozenset({
    'M Series', 'RT410FL-S', 'VSP-XXXXW-9M-YP', 'VSP-XXXXW-12M-YP',
})

ROW_RE = re.compile(
    r'<td><bdi>(.*?)</bdi></td>\s*<td>(.*?)</td>', re.S)

#: One localized sample per non-English locale (title / headers / statuses).
LOCALIZED = {
    'fr': {
        'title': 'UL et DLC par série',
        'headers': ('Série', 'Statut UL / DLC'),
        'positive': 'Homologué UL · DLC Standard',
        'negative': 'Non déclaré',
    },
    'es': {
        'title': 'UL y DLC por serie',
        'headers': ('Serie', 'Estado UL / DLC'),
        'positive': 'Homologado UL · DLC Standard',
        'negative': 'No declarado',
    },
    'de': {
        'title': 'UL und DLC nach Serie',
        'headers': ('Serie', 'UL-/DLC-Status'),
        'positive': 'UL-gelistet · DLC Standard',
        'negative': 'Nicht angegeben',
    },
    'ru': {
        'title': 'UL и DLC по сериям',
        'headers': ('Серия', 'Статус UL / DLC'),
        'positive': 'Сертифицировано UL · DLC Standard',
        'negative': 'Не заявлено',
    },
    'ar': {
        'title': 'UL و DLC حسب السلسلة',
        'headers': ('السلسلة', 'حالة UL / DLC'),
        'positive': 'مُدرج في UL · DLC Standard',
        'negative': 'غير معلن',
    },
}


class ProductsCertMatrixTests(TestCase):
    """The two-column series -> UL/DLC table on the products index."""

    def _block(self, path='/products/'):
        body = self.client.get(path, HTTP_HOST='localhost').content.decode()
        start = body.find('<section class="products-cert-matrix"')
        self.assertGreater(start, 0, '%s: certification matrix missing' % path)
        end = body.find('</section>', start)
        self.assertGreater(end, start, '%s: matrix section not closed' % path)
        return body[start:end]

    def test_matrix_has_two_columns_and_one_row_per_series(self):
        block = self._block()
        self.assertEqual(
            len(re.findall(r'<th scope="col">', block)), 2,
            'the matrix must be a two-column table')
        rows = ROW_RE.findall(block)
        self.assertEqual(len(rows), len(SERIES_MEMBERS),
                         'each sidebar series must appear exactly once')
        self.assertEqual({label for label, _ in rows}, set(SERIES_MEMBERS))

    def test_claim_matches_ul_dlc_slugs_and_nothing_else(self):
        """Positive rows are exactly the all-members-in-the-set series."""
        rows = dict(ROW_RE.findall(self._block()))
        for label, members in SERIES_MEMBERS.items():
            with self.subTest(series=label):
                expected = all(slug in UL_DLC_SLUGS for slug in members)
                self.assertEqual(
                    expected, label in CLAIMED_SERIES,
                    '%s: the literal decision and UL_DLC_SLUGS disagree' % label)
                self.assertEqual(
                    rows[label],
                    'UL Listed · DLC Standard' if expected else 'Not declared',
                    '%s: rendered status does not follow UL_DLC_SLUGS' % label)

    def test_no_certificate_numbers_or_unheld_schemes(self):
        block = self._block()
        self.assertIsNone(
            re.search(r'\b(?:UL|DLC)[\s-]?\d{2,}', block),
            'matrix carries a certificate number')
        for scheme in ('FIFA', 'SASO', 'G-Mark', 'G Mark'):
            self.assertNotIn(scheme, block,
                             'matrix claims %s, which the site does not hold'
                             % scheme)

    def test_every_locale_renders_translated_copy(self):
        english = ROW_RE.findall(self._block())
        for lang, copy in LOCALIZED.items():
            with self.subTest(lang=lang):
                block = self._block('/%s/products/' % lang)
                self.assertIn(copy['title'], block,
                              '%s: matrix title falls back to English' % lang)
                for header in copy['headers']:
                    self.assertIn(header, block,
                                  '%s: matrix header falls back to English'
                                  % lang)
                # Rows preserve the English order; labels are localized, so the
                # expected status is taken from the English row at that index.
                rows = ROW_RE.findall(block)
                self.assertEqual(len(rows), len(english),
                                 '%s: matrix lost rows' % lang)
                for index, (label, status) in enumerate(rows):
                    expected = (
                        copy['positive']
                        if english[index][0] in CLAIMED_SERIES
                        else copy['negative'])
                    self.assertEqual(
                        status, expected,
                        '%s: %s status is not translated' % (lang, label))
                for english_only in ('Not declared', 'UL and DLC by series',
                                     'UL / DLC status'):
                    self.assertNotIn(english_only, block,
                                     '%s: English copy leaked into the matrix'
                                     % lang)
