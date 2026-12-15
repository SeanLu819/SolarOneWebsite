"""Carousel thumbnail accessible-name guards (2026-12-15).

Why this exists
---------------
The three carousel templates rendered the thumbnail accessible name as::

    aria-label="{% blocktrans %}View image {{ forloop.counter }}{% endblocktrans %}"

``blocktrans`` cannot resolve a dotted variable: it turns the token into the
placeholder ``%(forloop.counter)s`` and the msgid ``View image %(forloop.counter)s``
landed in all six catalogs (since ``22cbc46``, v1.1.0). At render time Django
looked ``context["forloop.counter"]`` up, missed, and substituted the empty
string — live output was ``aria-label="View image "`` on every thumbnail.

Consequence: a screen-reader user heard the same meaningless "View image" for
every thumbnail and could not tell image 1 from image 4, while the malformed
msgids also kept the string "translated" only by accident (the number was
empty in every language).

What these guards assert
------------------------
1. Every ``.ps-thumb`` button of the three carousel templates carries the
   **1-based index** in its ``aria-label`` and no ``%(...)s`` placeholder
   residue leaks into the HTML.
2. The indexes are distinct and appear in document order ``1..N``. A future
   regression that renders the same number on every thumbnail (the classic
   "variable resolved to one value" bug) fails here.
3. Localized pages (fr/es/de/ru/ar) use the catalog translation, i.e. the
   label is NOT an English fallback, and the number survives translation.
4. No catalog (``.mo``) carries the dotted msgid again, and no template feeds
   a dotted variable into ``blocktrans``.

Expected label text is derived from the compiled catalogs — the same lookup
Django performs at runtime — because the translation itself IS the contract
here; the numbers and the non-fallback property are asserted literally.
"""
import gettext as gettext_module
import html
import os
import re

from django.conf import settings
from django.test import SimpleTestCase, TestCase

#: msgid produced by ``{% blocktrans with counter=forloop.counter %}``.
MSGID = 'View image %(counter)s'

#: Pages that render the shared carousel, one per template. ``m-series`` is a
#: ``page_layout=overview`` product (product_overview.html), ``fl6m`` a leaf
#: detail product (product_detail.html), the project lives in project_detail.html.
CAROUSEL_PAGES = (
    ('product_detail', '/products/fl6m/'),
    ('product_overview', '/products/m-series/'),
    ('project_detail', '/projects/football-field-led-retrofit/'),
)

LANGS = ('en', 'fr', 'es', 'de', 'ru', 'ar')
NON_EN = ('fr', 'es', 'de', 'ru', 'ar')

THUMB_BUTTON = re.compile(r'<button class="ps-thumb[^"]*"[^>]*>')
ARIA_LABEL = re.compile(r'aria-label="([^"]*)"')
INDEX = re.compile(r'data-index="(\d+)"')

#: Any leftover interpolation placeholder, e.g. ``%(counter)s`` / ``%(x.y)s``.
PLACEHOLDER_RESIDUE = re.compile(r'%\([^)]*\)s')


def _catalog(lang):
    path = os.path.join(settings.BASE_DIR, 'locale', lang, 'LC_MESSAGES',
                        'django.mo')
    with open(path, 'rb') as fh:
        return gettext_module.GNUTranslations(fh)._catalog


def _expected_label(lang, number):
    """What the aria-label must read for the ``number``-th thumbnail."""
    translated = _catalog(lang).get(MSGID)
    assert translated, f'{MSGID!r} missing from the {lang} catalog'
    return translated % {'counter': number}


def _thumb_labels(body):
    """[(aria-label, data-index)] for every thumbnail button, in order."""
    out = []
    for button in THUMB_BUTTON.findall(body):
        label = ARIA_LABEL.search(button)
        index = INDEX.search(button)
        out.append((html.unescape(label.group(1)) if label else None,
                    index.group(1) if index else None))
    return out


class ThumbAriaLabelRenderedTests(TestCase):
    """The rendered carousel thumbnails name themselves distinctively."""

    def _labels(self, path):
        resp = self.client.get(path, HTTP_HOST='localhost')
        self.assertEqual(resp.status_code, 200, path)
        thumbs = _thumb_labels(resp.content.decode('utf-8'))
        self.assertGreaterEqual(
            len(thumbs), 2,
            f'{path} 的画廊不足两张缩略图，这条守卫失去意义（测得 {len(thumbs)}）')
        return thumbs

    def test_index_is_in_the_label_and_placeholders_never_leak(self):
        for name, path in CAROUSEL_PAGES:
            with self.subTest(template=name):
                for label, _index in self._labels(path):
                    self.assertTrue(label, f'{name}: 缩略图没有 aria-label')
                    self.assertNotRegex(
                        label, PLACEHOLDER_RESIDUE,
                        f'{name}: aria-label 里漏出了插值占位符：{label!r}')
                    # 序号必须真的进来了（旧缺陷是 "View image " 后面什么都没有）。
                    self.assertRegex(
                        label, r'\d',
                        f'{name}: aria-label 没有序号：{label!r}')

    def test_each_thumbnail_gets_its_own_number(self):
        for name, path in CAROUSEL_PAGES:
            with self.subTest(template=name):
                labels = [label for label, _ in self._labels(path)]
                numbers = [int(re.search(r'\d+', label).group()) for label in labels]
                self.assertEqual(
                    numbers, list(range(1, len(labels) + 1)),
                    f'{name}: 序号必须与缩略图顺序一一对应，实际 {numbers}')

    def test_label_matches_the_catalog_translation(self):
        for lang in LANGS:
            prefix = '' if lang == 'en' else f'/{lang}'
            for name, path in CAROUSEL_PAGES:
                with self.subTest(lang=lang, template=name):
                    labels = [label for label, _ in
                              self._labels(prefix + path)]
                    expected = [_expected_label(lang, i)
                                for i in range(1, len(labels) + 1)]
                    self.assertEqual(
                        labels, expected,
                        f'{name} 在 {lang} 下的 aria-label 与目录译文不一致')

    def test_localized_labels_are_not_english_fallbacks(self):
        for lang in NON_EN:
            for name, path in CAROUSEL_PAGES:
                with self.subTest(lang=lang, template=name):
                    labels = [label for label, _ in
                              self._labels(f'/{lang}{path}')]
                    english = [_expected_label('en', i)
                               for i in range(1, len(labels) + 1)]
                    self.assertNotEqual(
                        labels, english,
                        f'{name} 在 {lang} 下回退了英文 aria-label')
                    self.assertNotIn(
                        'View image', ''.join(labels),
                        f'{name} 在 {lang} 下仍出现英文 "View image"')

    def test_translation_keeps_the_number_placeholder(self):
        """五个非英语目录都真的带 %(counter)s（否则序号会被静默丢弃）。"""
        for lang in NON_EN:
            translated = _catalog(lang).get(MSGID, '')
            self.assertIn(
                '%(counter)s', translated,
                f'{lang} 的译文缺少 %(counter)s：{translated!r}')
            self.assertNotEqual(
                translated, MSGID,
                f'{lang} 的译文等于英文原文（未真正翻译）')


class ThumbAriaLabelSourceTests(SimpleTestCase):
    """None of this can come back through the template or the catalogs."""

    TEMPLATE_DIR = os.path.join(settings.BASE_DIR, 'templates')

    #: {% blocktrans ... %}...{% endblocktrans %} — the body's variables are the
    #: ones Django turns into ``%(name)s`` placeholders.
    BLOCKTRANS = re.compile(
        r'{%\s*blocktrans(?:late)?\b.*?%}(.*?){%\s*endblocktrans(?:late)?\s*%}',
        re.S)
    TEMPLATE_VAR = re.compile(r'{{\s*([^}]+?)\s*}}')

    def _templates(self):
        for name in sorted(os.listdir(self.TEMPLATE_DIR)):
            if name.endswith('.html'):
                yield name, os.path.join(self.TEMPLATE_DIR, name)

    def test_no_dotted_variable_inside_blocktrans(self):
        offenders = []
        for name, path in self._templates():
            with open(path, encoding='utf-8') as fh:
                source = fh.read()
            for body in self.BLOCKTRANS.findall(source):
                for var in self.TEMPLATE_VAR.findall(body):
                    # 允许过滤器（`{{ n|default:0 }}`），但不允许带点号的变量：
                    # blocktrans 解析不了 `forloop.counter`，序号会渲染成空串。
                    base = var.split('|')[0].strip()
                    if '.' in base:
                        offenders.append(f'{name}: {{{{ {var} }}}}')
        self.assertEqual(
            [], offenders,
            'blocktrans 里的带点号变量无法解析，序号会被静默丢弃：%s' % offenders)

    def test_catalogs_have_no_dotted_placeholder_msgid(self):
        for lang in LANGS:
            catalog = _catalog(lang)
            bad = [msgid for msgid in catalog if 'forloop.' in msgid]
            self.assertEqual(
                [], bad,
                f'{lang} 目录里还有畸形的带点号 msgid：{bad}')
            bad_trans = [value for value in catalog.values()
                         if isinstance(value, str) and 'forloop.' in value]
            self.assertEqual(
                [], bad_trans,
                f'{lang} 目录里还有带点号的畸形占位符：{bad_trans}')

    def test_carousel_templates_use_the_named_counter(self):
        for name in ('product_detail.html', 'product_overview.html',
                     'project_detail.html'):
            path = os.path.join(self.TEMPLATE_DIR, name)
            with open(path, encoding='utf-8') as fh:
                source = fh.read()
            self.assertIn(
                '{% blocktrans with counter=forloop.counter %}View image '
                '{{ counter }}{% endblocktrans %}', source,
                f'{name} 的缩略图 aria-label 没有用 with counter=forloop.counter')
