"""Freeze the growth of source-text assertions (2026-12-15).

Why this exists
---------------
``pages/**/*.py`` carries a large mass of tests that read a template / CSS file
and assert on its *source text*. They look cheap, but they have already
produced false-green runs:

* the ``product_detail.html`` LCP image was wrapped in an ``{% if %}`` — the
  ``<img>`` was still in the source, the assertion stayed green, and the
  browser got no image at all;
* ``base.html``'s ``html.js`` injection lost its CSP nonce — the string was
  still in the source while every reveal element stayed ``opacity: 0``;
* the general shape: asserting "the template contains this text" instead of
  "the user gets this after rendering".

The rule from now on: this count is **frozen and may only shrink**. Any new
source-text assertion fails the guard — switch to a rendered assertion
(``self.client.get(...).content``) or to evidence that is not template source.
The 145 existing occurrences are NOT rewritten in this batch (cost L); when one
is migrated, lower ``BASELINE`` in the same commit.

Measured 2026-12-15: 145 occurrences across 21 modules (85 of them in
``pages/tests.py``). The 140 in the task brief was an older tally — it missed
``tests_build_failclosed.py`` (4) and ``tests_contrast_accent.py`` (2) and still
counted one read that the nav/hero migration in this batch turned into a
render-time assertion, which is exactly the 145 − 140 offset.
"""
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

PAGES_DIR = Path(settings.BASE_DIR, 'pages')

#: Frozen baseline — only ever lower this number.
BASELINE = 145

#: Built by concatenation so this module's own source never counts itself in.
NEEDLE = 'read_' + 'text('

HINT = (
    '新增「读源码再断言文本」的测试会让假绿继续扩散：模板里的字符串还在，'
    '渲染出来的页面却可能已经坏了。请改成渲染后断言'
    '（self.client.get(path, HTTP_HOST="localhost").content.decode()），'
    '或断言源码以外的事实。'
)


def _occurrences():
    """{relative module path: occurrence count} for every non-zero module."""
    counts = {}
    for path in sorted(PAGES_DIR.rglob('*.py')):
        hits = path.read_bytes().decode('utf-8').count(NEEDLE)
        if hits:
            counts[path.relative_to(settings.BASE_DIR).as_posix()] = hits
    return counts


class SourceTextAssertionBaselineTests(SimpleTestCase):
    """``read_text``-style source assertions may not grow."""

    def _table(self, counts):
        return '\n'.join(f'  {count:>4}  {name}'
                         for name, count in sorted(counts.items()))

    def test_extractor_sees_the_corpus(self):
        """防止守卫退化成恒真（提取器抓空时下面两条会假绿）。"""
        counts = _occurrences()
        self.assertGreaterEqual(
            len(counts), 15,
            f'只扫到 {len(counts)} 个模块，提取器已失效：{sorted(counts)}')
        self.assertIn('pages/tests.py', counts,
                      '没在 pages/tests.py 里认出源码断言，提取器口径错了')

    def test_source_text_assertions_do_not_grow(self):
        counts = _occurrences()
        total = sum(counts.values())
        self.assertLessEqual(
            total, BASELINE,
            f'源码文本断言从 {BASELINE} 涨到了 {total}。{HINT}\n'
            f'当前分布（处 / 模块）：\n{self._table(counts)}')

    def test_baseline_is_not_stale(self):
        """基线只许缩小：改掉了存量就把 BASELINE 一起改小。"""
        total = sum(_occurrences().values())
        if total >= BASELINE:
            return
        self.fail(
            f'源码文本断言已降到 {total} 处，但 BASELINE 还写着 {BASELINE}。'
            '请把它改小（基线必须反映现实，否则下次增长检测会失真）。')
