"""Guard: the three measured project results and their six-locale copies.

2026-12-19: the user supplied measured figures for three venues. Two had an
empty ``results`` field entirely (North Creek, National Olympic Sports Center
tennis courts); Nanshan had prose but no measurement. All figures are facts
supplied by the user, so the guard derives every expected token from
``seed_data.json`` rather than restating it here — a spec edit fails here
instead of ageing in silence.

The standard's English name was verified against the official JGJ 153-2016
title ("Standard for lighting design and test of sports venues"); PA / TA are
that standard's own symbols for principal area / total area.

Invariants:
* each of the three projects carries a non-empty English results string;
* every locale carries a results string that keeps the measurement tokens
  (numbers, units, PA/TA, the standard code) intact — translation may not drop
  or alter a fact;
* no results string contains literal HTML markup: ``nl2para`` escapes all
  inline tags, so ``<strong>`` would render as visible text;
* the rendered localized pages show the localized text, never the English.
"""
import html
import re
from pathlib import Path

from django.conf import settings
from django.test import TestCase

LANGS = ('fr', 'es', 'de', 'ru', 'ar')
TARGETS = (
    'north-creek-community-center',
    'national-olympic-sports-center-beijing-tennis-cour',
    'nanshan-ski-village',
)
MODEL_FIX_SLUG = 'beijing-international-tennis-center'
# Tokens that are facts, not prose — translation may not drop or alter a fact.
# Units are compared by *number* only: "lux"/"люкс"/"لوكس" are one unit in
# each locale, so comparing spellings would reject a correct translation.
# The standard code and the PA/TA/IES symbols stay verbatim.
FACT_TOKEN_RE = re.compile(
    r'\b\d+(?:[.,]\d+)?(?=\s*(?:fc|lux|люкс|لوكس)\b)'
    r'|\bJGJ\s*153[-‑]2016\b'
    r'|\bPA\b|\bTA\b'
    r'|\bIES\b',
    re.IGNORECASE,
)


def _seed():
    path = Path(settings.BASE_DIR) / 'seed_data.json'
    import json
    with open(path, encoding='utf-8') as fh:
        return json.load(fh)


def _text(value):
    value = re.sub(r'<[^>]+>', ' ', value)
    value = html.unescape(value)
    return re.sub(r'\s+', ' ', value).strip()


def _fact_tokens(value):
    """Normalised multiset of *main* measurement tokens in a results string.

    2026-12-21: the English page carries an auxiliary converted unit in
    parentheses (`500 lux (≈46 fc)`), so comparison must ignore the auxiliary
    parenthetical; otherwise a legitimate translation would look like a lost
    fact. The main unit value is what every locale must keep.
    """
    main = re.sub(r'\s*\(≈[^)]*\)', '', value or '')
    found = FACT_TOKEN_RE.findall(main)
    return sorted(t.upper().replace('‑', '-').replace(' ', '') for t in found)


class ProjectResultsDataTests(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        projects = {p['slug']: p for p in _seed()['projects']}
        cls.projects = {slug: projects[slug] for slug in TARGETS}

    def test_all_three_projects_have_english_results(self):
        for slug, project in self.projects.items():
            self.assertTrue(
                (project.get('results') or '').strip(),
                '%s: English results is empty' % slug)

    def test_every_locale_keeps_the_measurement_tokens(self):
        for slug, project in self.projects.items():
            expected = _fact_tokens(project.get('results'))
            self.assertTrue(expected,
                            '%s: English results has no measurable token' % slug)
            translations = project.get('translations') or {}
            for lang in LANGS:
                value = ((translations.get(lang) or {}).get('results') or '').strip()
                self.assertTrue(value, '%s: %s results missing' % (slug, lang))
                self.assertEqual(
                    _fact_tokens(value), expected,
                    '%s: %s results changed a measurement token' % (slug, lang))

    def test_no_results_string_contains_literal_html(self):
        for slug, project in self.projects.items():
            values = [project.get('results') or '']
            translations = project.get('translations') or {}
            for lang in LANGS:
                values.append((translations.get(lang) or {}).get('results') or '')
            for value in values:
                self.assertNotIn('<strong>', value,
                                 '%s: literal <strong> renders as visible text' % slug)
                self.assertNotIn('</strong>', value,
                                 '%s: literal </strong> renders as visible text' % slug)

    def test_tennis_pa_uses_standard_term_and_states_horizontal_illuminance(self):
        """JGJ 153-2016 2.1.10/2.1.11: PA = 'principal area', TA = 'total area'.

        Table 4.2.3 lists 500/300 as horizontal illuminance (Eh). 'principal
        playing area' is not the standard term and must not appear in any
        locale; the English line must say the figures are horizontal.
        """
        project = self.projects['national-olympic-sports-center-beijing-tennis-cour']
        english = project.get('results') or ''
        self.assertIn('principal area', english,
                      'EN results must use the standard term "principal area"')
        self.assertNotIn('principal playing area', english,
                         'EN results must not use the non-standard "playing area"')
        self.assertIn('illuminance', english.lower(),
                      'EN results must state the figures are illuminance')
        # Wrong term must not survive in any translation either.
        for lang in LANGS:
            value = (project.get('translations', {}).get(lang, {}) or {}).get('results') or ''
            self.assertNotIn('playing area', value,
                             '%s: non-standard "playing area" in results' % lang)

    def test_beijing_tennis_model_matches_its_related_product_family(self):
        """The Beijing tennis case must not sell RT410 in prose but link RT590.

        The two lines drifted in 2026-12: prose said RT410FL-S160W while the
        related-product picker pointed at rt590fl-s (a FLOODLIGHT page). The
        user resolved it as "unify on RT410". Derive the expected family from
        the related slug itself so a future rename fails here, not in prose.
        """
        project = next(p for p in _seed()['projects']
                       if p['slug'] == MODEL_FIX_SLUG)
        related = project.get('related_product_slugs') or []
        self.assertEqual(related, ['rt410-series'],
                         'Beijing tennis must link the RT410 series hub')
        self.assertNotIn('S160W', project.get('results') or '',
                         'S160W was the RT590 wattage, not an RT410 model')
        self.assertIn('RT410FL-S', project.get('results') or '',
                      'prose must name the RT410 product line')
        # Every locale must agree: no stale RT590/S160W copy left behind.
        for lang in LANGS:
            value = (project.get('translations', {}).get(lang, {}) or {}).get('results') or ''
            self.assertNotIn('S160W', value,
                             '%s: stale S160W model in Beijing tennis copy' % lang)
            self.assertIn('RT410FL-S', value,
                          '%s: RT410 product line missing from Beijing tennis copy' % lang)

    def test_localized_pages_render_localized_not_english(self):
        for slug, project in self.projects.items():
            english = _text(project.get('results') or '')
            localized = _text(
                (project.get('translations', {}).get('fr', {}) or {}).get('results') or '')
            if not english or not localized:
                continue
            response = self.client.get('/fr/projects/%s/' % slug, HTTP_HOST='localhost')
            self.assertEqual(response.status_code, 200)
            body = _text(response.content.decode('utf-8'))
            self.assertIn(localized, body,
                          '%s: French results did not render' % slug)
            self.assertNotIn(english, body,
                             '%s: English results leaked into French page' % slug)
