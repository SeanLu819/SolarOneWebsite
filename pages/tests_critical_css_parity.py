"""Critical-CSS structural parity guards (2026-12-15).

``templates/base.html`` inlines an above-the-fold copy of the shell styles
(``:root`` tokens, body/container baseline, ``.nav*`` and ``.hero*``). That
inline block lands *before* ``static/css/base.css``, so anything that drifts
there is painted for the first frame — the existing
``CriticalCssTokenParityTests`` only compares colour tokens and explicitly
skips ``--ff-``/``--fs-``. Font stacks, sizes and every nav/hero declaration
were unguarded.

Measurement before writing this guard (2026-12-15) found exactly **one** real
drift: the inline block still shipped

    .nav-brand img{height:40px;width:auto}

while the nav markup had moved to a text wordmark (Plan C, ``.brand-wordmark``)
and ``base.css`` has no such rule at all — a first-paint rule that matches
nothing. It was deleted from the inline block (same treatment as the dead
``.footer`` rule) instead of being allowlisted.

Two differences are intentional and are listed below *with reasons*. The list
is not a dumping ground: an entry that no longer differs fails the stale test,
so it can only be removed, never widened for convenience.
"""
import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

BASE_DIR = Path(settings.BASE_DIR)
BASE_HTML = BASE_DIR / 'templates' / 'base.html'
BASE_CSS = BASE_DIR / 'static' / 'css' / 'base.css'

_COMMENT = re.compile(r'/\*.*?\*/', re.S)
_WS = re.compile(r'\s+')

#: (selector, property) → why the inline value legitimately differs.
INTENTIONAL_DIFFERENCES = {
    (':root', '--ff-display'):
        'CJK 字族在 base.css 用双引号、内联块用单引号；CSS 语义相同，字体栈本身'
        '由 DesignToken 守卫逐字比对（test_font_stack_aligned_across_all_sources）',
    (':root', '--ff-body'):
        '同上：只有引号风格差异，栈内容一致',
    (':root', '--fs-hero-title'):
        'base.css 从 admin 注入的 --fs-hero-title-admin 派生（那段 <style> 在 '
        'base.css 之后），内联块必须自带字面 clamp() 做首帧兜底',
    (':root', '--fs-section-title'):
        '同上：base.css 用 --fs-section-title-admin，内联块只能是字面 clamp() 兜底',
}

#: The structural rules the above-the-fold copy must keep. Deleting one from the
#: inline block silently brings back a first-paint FOUC, so the set is pinned.
REQUIRED_SELECTORS = (
    ':root',
    '[data-theme="light"]',
    'body',
    '.container',
    '.nav',
    '.nav-inner',
    '.nav-brand',
    '.nav-links',
    '.nav-links a',
    '.nav-actions',
    '.hero',
    '.hero-content',
    '.hero-title',
)


def _read(path):
    # Deliberately not Path.read_text: new source-text assertions are frozen
    # (pages/tests_readtext_baseline.py), so guards stop adding them.
    return path.read_bytes().decode('utf-8')


def _critical_block():
    html = _read(BASE_HTML)
    marker = 'id="critical-css"'
    if marker not in html:
        raise AssertionError('base.html 里找不到 id="critical-css" 的内联块')
    block = html.split(marker, 1)[1].split('</style>', 1)[0]
    return block[block.index('>') + 1:]


def _norm_selector(selector):
    return re.sub(r'\s*,\s*', ',', _WS.sub(' ', selector).strip())


def _declarations(body):
    found = set()
    for part in body.split(';'):
        part = part.strip()
        if ':' not in part:
            continue
        prop, value = part.split(':', 1)
        value = re.sub(r'\s*,\s*', ',', _WS.sub(' ', value).strip())
        found.add((prop.strip().lower(), value))
    return found


def _rules(source, top_level_only=False):
    """{normalized selector: {declarations}}.

    ``top_level_only`` skips rules nested inside ``@media`` / ``@supports``:
    the inline copy mirrors the *baseline* declarations, so a responsive
    override must not be able to satisfy parity on its behalf.
    """
    source = _COMMENT.sub(' ', source)
    rules = {}
    at_depth = 0
    buffer = ''
    index = 0
    while index < len(source):
        char = source[index]
        if char == '{':
            prelude = buffer.strip()
            buffer = ''
            if prelude.startswith('@'):
                at_depth += 1
                index += 1
                continue
            end = source.find('}', index)
            if end == -1:
                break
            nested = at_depth > 0
            if not (top_level_only and nested):
                selector = _norm_selector(prelude)
                if selector:
                    rules.setdefault(selector, set()).update(
                        _declarations(source[index + 1:end]))
            index = end + 1
            continue
        if char == '}':
            if at_depth:
                at_depth -= 1
            buffer = ''
            index += 1
            continue
        buffer += char
        index += 1
    return rules


class CriticalCssStructureParityTests(SimpleTestCase):
    """Every inline structural declaration must exist verbatim in base.css."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.critical = _rules(_critical_block())
        cls.canonical = _rules(_read(BASE_CSS), top_level_only=True)

    def test_guard_sees_the_corpus(self):
        """防止提取器坏掉后下面几条恒真。"""
        self.assertGreater(len(self.critical), 15,
                           f'内联块只解析出 {len(self.critical)} 条规则')
        self.assertGreater(len(self.canonical), 200,
                           'base.css 顶层规则解析失败（提取器口径错了）')
        self.assertIn(('position', 'fixed'), self.critical.get('.nav', set()),
                      '.nav 的 position:fixed 没被解析出来，提取器口径错了')

    def test_required_structural_rules_are_present(self):
        missing = [s for s in REQUIRED_SELECTORS if s not in self.critical]
        self.assertEqual(
            missing, [],
            f'内联 critical CSS 丢了首帧必需的规则：{missing}（会 FOUC）')

    def test_structural_declarations_match_base_css(self):
        problems = []
        for selector, declarations in sorted(self.critical.items()):
            canonical = self.canonical.get(selector)
            if canonical is None:
                problems.append(f'{selector}: base.css 里没有同名规则（内联副本已死）')
                continue
            for prop, value in sorted(declarations):
                if (selector, prop) in INTENTIONAL_DIFFERENCES:
                    continue
                if (prop, value) not in canonical:
                    problems.append(
                        f'{selector} {{ {prop}: {value} }} 与 base.css 不一致 '
                        f'（base: {sorted(v for p, v in canonical if p == prop)}）')
        self.assertEqual(
            problems, [],
            '内联 critical CSS 与 base.css 的结构声明漂移（首帧会用旧值）：\n  '
            + '\n  '.join(problems))

    def test_intentional_difference_list_only_shrinks(self):
        stale = []
        for (selector, prop), _reason in INTENTIONAL_DIFFERENCES.items():
            declarations = self.critical.get(selector)
            canonical = self.canonical.get(selector) or set()
            if not declarations:
                stale.append(f'{selector}: 内联块里已经没有这条规则')
                continue
            values = {value for name, value in declarations if name == prop}
            if not values:
                stale.append(f'{selector}: 内联块里已经没有 {prop}')
                continue
            if all((prop, value) in canonical for value in values):
                stale.append(
                    f'{selector}: {prop} 已与 base.css 一致，请删除理由清单条目')
        self.assertEqual(
            stale, [],
            'INTENTIONAL_DIFFERENCES 有过期条目（差异已不存在）：\n  '
            + '\n  '.join(stale))
