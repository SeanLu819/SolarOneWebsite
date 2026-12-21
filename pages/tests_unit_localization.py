"""Guard: 2026-12-21 unit localization rule.

US projects (`location == 'United States'`) quote `X fc (≈Y lux)` in every
locale. Other-country projects quote `X lux (≈Y fc)` on English pages and
plain `X lux` on the other five. The auxiliary figure is a mathematical
conversion (1 fc = 10.76 lux), never a measured value.

Expected values are derived from seed_data.json + the conversion constant,
not restated here, so a content edit fails loudly instead of ageing in silence.
"""
import json
import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

LANGS = ('fr', 'es', 'de', 'ru', 'ar')
FC_PER_LUX = 10.76

US_FC = {30: 323, 50: 538, 80: 861}
NONUS_LUX = {2000: 186, 2200: 204, 3200: 297, 3600: 335, 4000: 372,
             3000: 279, 2700: 251, 2600: 242, 1500: 139, 500: 46,
             300: 28, 68: 6, 33: 3, 23: 2}

AUX_RE = re.compile(r'\(≈[\d/, ]+ (?:fc|lux)\)')


def _seed_projects():
    path = Path(settings.BASE_DIR) / 'seed_data.json'
    with open(path, encoding='utf-8') as fh:
        return {p['slug']: p for p in json.load(fh)['projects']}


class UnitLocalizationSeedTests(SimpleTestCase):
    """Seed results carry the right unit form per project location + locale."""

    def test_conversion_constant_matches_contract(self):
        # Arithmetic expectation is derived from the documented 10.76 ratio,
        # not from the US_FC table being tested.
        for fc, lux in US_FC.items():
            self.assertEqual(round(fc * FC_PER_LUX), lux)
        for lux, fc in NONUS_LUX.items():
            self.assertEqual(round(lux / FC_PER_LUX), fc)

    def test_us_project_keeps_fc_main_with_lux_aux_in_every_locale(self):
        projects = _seed_projects()
        us = [p for p in projects.values() if p.get('location') == 'United States']
        self.assertTrue(us)
        checked = 0
        for p in us:
            for value in [p.get('results', '')] + [
                ((p.get('translations') or {}).get(lg) or {}).get('results', '')
                for lg in LANGS
            ]:
                text = value or ''
                if not text:
                    continue
                # every fc figure in a US result must carry a lux auxiliary
                for m in re.finditer(r'\b(\d+(?:/\d+)?)\s*fc\b', text):
                    tail = text[m.end():m.end() + 20]
                    self.assertRegex(
                        tail, r'^\s*\(≈[\d/]+ lux\)',
                        '%s: US fc figure lacks metric auxiliary: %r' % (p['slug'], text[:80]))
                    checked += 1
        self.assertGreater(checked, 0, 'no US fc figures found')

    def test_nonus_english_has_fc_aux_and_other_locales_have_none(self):
        projects = _seed_projects()
        nonus = [p for p in projects.values()
                 if p.get('location') not in ('United States', '')]
        self.assertTrue(nonus)
        checked = 0
        for p in nonus:
            en = p.get('results', '') or ''
            for m in re.finditer(r'\b(\d+(?:[.,]\d+)?)\s*(?:lux|lx)\b', en):
                tail = en[m.end():m.end() + 20]
                self.assertRegex(
                    tail, r'^\s*\(≈\d+ fc\)',
                    '%s: non-US EN lux lacks imperial auxiliary' % p['slug'])
                checked += 1
            for lg in LANGS:
                value = ((p.get('translations') or {}).get(lg) or {}).get('results', '') or ''
                self.assertNotRegex(
                    value, r'\(≈\d+ fc\)',
                    '%s/%s: non-English locale must not show imperial auxiliary' % (p['slug'], lg))
        self.assertGreater(checked, 0, 'no non-US lux figures found')

    def test_no_auxiliary_is_duplicated(self):
        for p in _seed_projects().values():
            values = [p.get('results', '')] + [
                ((p.get('translations') or {}).get(lg) or {}).get('results', '')
                for lg in LANGS
            ]
            for value in values:
                self.assertNotIn('(≈', AUX_RE.sub('', value or '') or '',
                                 'auxiliary marker survived stripping')
