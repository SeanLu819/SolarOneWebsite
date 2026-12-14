"""P3 front-end detail guards (2026-12-14).

Four unrelated-but-same-batch fixes, each with its own contract:

1. **Inline style convergence.** ``about.html`` / ``contact.html`` /
   ``stadium_lighting.html`` / ``projects.html`` carried ~210 ``style="…"``
   attributes. They now live in ``static/css/base.css`` classes. Two things
   must stay true or the refactor silently rots:
     * the four templates contain **no** ``style="`` attribute any more,
     * they contain **no** ``@media`` either — hoisting a page style must not
       sneak a breakpoint into a template (N-31 only whitelists the values,
       it would happily accept a new breakpoint written in a template).
2. **Cookie banner a11y.** ``#cookie-banner`` is ``role="dialog"``; it also
   needs ``aria-modal``, focus moved into the banner on open, focus returned on
   close, and Escape to close it.
3. **Error pages.** The 404/500 body links home with ``{% url 'home' %}`` so the
   link follows the active language prefix (English has no ``/en/``).
4. **fonts.css header.** The comment states how many ``@font-face`` blocks the
   file declares and that Inter is variable. A stale number is how the previous
   "28 Inter faces" claim survived the merge to 7 variable faces.
"""

import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase
from django.urls import reverse
from django.utils import translation

BASE = Path(settings.BASE_DIR)
TEMPLATES = BASE / 'templates'
BASE_CSS = BASE / 'static' / 'css' / 'base.css'
FONTS_CSS = BASE / 'static' / 'css' / 'fonts.css'

#: The four pages whose inline styles were hoisted in this batch.
CONVERGED_TEMPLATES = (
    'about.html',
    'contact.html',
    'projects.html',
    'stadium_lighting.html',
)


class InlineStyleConvergenceTests(SimpleTestCase):
    """The four converged templates must stay free of inline styling."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.sources = {
            name: (TEMPLATES / name).read_text(encoding='utf-8')
            for name in CONVERGED_TEMPLATES
        }
        cls.css = BASE_CSS.read_text(encoding='utf-8')

    def test_no_inline_style_attribute_remains(self):
        offenders = {name: src.count('style="')
                     for name, src in self.sources.items() if 'style="' in src}
        self.assertEqual(
            offenders, {},
            '这些页面的内联样式应全部落在 base.css 里（新增请用类，别再写 style=）')

    def test_no_media_query_is_written_inside_a_template(self):
        offenders = {name: src.count('@media')
                     for name, src in self.sources.items() if '@media' in src}
        self.assertEqual(
            offenders, {},
            '断点只允许写在 base.css（N-31 白名单只校验取值，模板里的新断点会漏网）')

    def test_hoisted_classes_keep_their_original_values(self):
        """Spot-pin one declaration per hoisted block.

        The class/CSS parity guard only proves a rule *exists*; these pin the
        values that the inline attributes used to carry, so an accidental edit
        to a hoisted class fails here instead of showing up in a screenshot.
        """
        cases = (
            ('.about-band--hero { padding: 100px 0 80px;', 'about story band'),
            ('.about-optic-figure {', 'about optics figure'),
            ('.about-service-num {', 'about service number disc'),
            ('.contact-section { padding: 100px 0 40px; }', 'contact hero band'),
            ('.contact-agent-logo { width: 90px; height: 90px; object-fit: contain; }',
             'agent logo square'),
            ('.pagination-btn--num { width: 36px; height: 36px; }',
             'pagination page-number box'),
            ('.stadium-selection-table td {', 'stadium table cell'),
            ('.stadium-note { margin: -48px 0 72px; }', 'stadium table note'),
        )
        missing = [label for needle, label in cases if needle not in self.css]
        self.assertEqual(missing, [], f'base.css 缺少搬迁后的规则：{missing}')

    def test_page_css_blocks_survive_without_breakpoints(self):
        """projects.html still owns its page-scoped rule (no @media needed)."""
        self.assertIn('{% block page_css %}', self.sources['projects.html'])
        self.assertIn('.project-card-link {', self.sources['projects.html'])
        self.assertIn('{% block page_css %}', self.sources['contact.html'])


class CookieBannerA11yTests(SimpleTestCase):
    """`#cookie-banner` must behave like the dialog it claims to be."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.src = (TEMPLATES / 'base.html').read_text(encoding='utf-8')

    def test_banner_is_marked_as_a_modal_dialog(self):
        self.assertRegex(
            self.src,
            r'id="cookie-banner"[^>]*role="dialog"[^>]*aria-modal="true"',
            'cookie 横幅只有 role="dialog"，缺 aria-modal')
        self.assertRegex(
            self.src,
            r'id="cookie-banner"[^>]*tabindex="-1"',
            '横幅要能接收程序化焦点（tabindex="-1"）')

    def test_focus_is_moved_into_the_banner_on_open(self):
        self.assertRegex(
            self.src,
            r"banner\.style\.display = 'block';\s*\n\s*banner\.focus\(\);",
            '打开横幅时必须把焦点移入（否则键盘用户仍在页面背后）')

    def test_focus_returns_to_the_previously_focused_element(self):
        self.assertIn('document.activeElement', self.src,
                      '关闭前必须记住原来的焦点位置')
        self.assertRegex(
            self.src,
            r'previouslyFocused\.focus\(\)',
            '关闭后必须把焦点归还给原来的元素')

    def test_escape_closes_the_banner_without_granting_consent(self):
        # Scope to the cookie-banner script: base.html has an earlier Escape
        # handler for the mobile drawer, which must not satisfy this guard.
        cookie_js = self.src.split("var banner = document.getElementById('cookie-banner')",
                                   1)[1]
        self.assertRegex(
            cookie_js,
            r"e\.key === 'Escape'",
            '缺 Esc 关闭')
        # Escape must not record "accepted": dismissing is never consent.
        esc_block = cookie_js.split("e.key === 'Escape'", 1)[1][:220]
        self.assertIn("finish('rejected')", esc_block,
                      'Esc 关闭不得等同同意；应记录 rejected')
        self.assertNotIn("finish('accepted')", esc_block,
                         'Esc 关闭不得写入 accepted')


class ErrorPageHomeLinkTests(SimpleTestCase):
    """The 404/500 CTA must follow the active language prefix."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.src = (TEMPLATES / 'includes' / 'error_page.html').read_text(
            encoding='utf-8')

    def test_home_link_uses_the_named_route(self):
        self.assertIn("{% url 'home' %}", self.src,
                      '错误页的返回首页链接必须用 url 反向，不能写死 "/"')
        self.assertNotIn('href="/"', self.src,
                         '写死 "/" 会把 /fr/ 等语种用户送回英文首页')

    def test_home_resolves_per_language(self):
        self.assertEqual(reverse('home'), '/',
                         '英文站点无语言前缀')
        with translation.override('fr'):
            self.assertEqual(reverse('home'), '/fr/',
                             '其它语种必须带前缀，因此不能写死 "/"')


class FontsHeaderConsistencyTests(SimpleTestCase):
    """The fonts.css header must describe the file it introduces."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.src = FONTS_CSS.read_text(encoding='utf-8')
        cls.declarations = len(re.findall(r'^\s*@font-face\s*\{',
                                          cls.src, re.M))

    def test_header_count_matches_the_declarations(self):
        m = re.search(r'(\d+)\s*@font-face', self.src)
        self.assertIsNotNone(
            m, 'fonts.css 头部注释必须写明 @font-face 数量')
        self.assertEqual(
            int(m.group(1)), self.declarations,
            '头部注释的 @font-face 数量与实际声明不一致')

    def test_header_states_inter_is_variable(self):
        header = self.src.split('*/', 1)[0]
        self.assertIn('VARIABLE', header,
                      '头部注释必须说明 Inter 是可变字体（否则有人会再按字重拆成 4 份）')
        self.assertIn('font-weight: 100 900', self.src,
                      '可变字体必须声明字重范围')


class MediaQueryConsolidationTests(SimpleTestCase):
    """base.css media blocks: consolidated, still on the N-31 whitelist."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.css = BASE_CSS.read_text(encoding='utf-8')
        cls.no_comments = re.sub(r'/\*.*?\*/', '', cls.css, flags=re.S)

    def test_no_single_line_media_block_remains(self):
        """The 18 one-declaration blocks were all written on a single line."""
        leftovers = re.findall(r'@media[^{\n]*\{[^{}\n]*\}', self.no_comments)
        self.assertEqual(
            leftovers, [],
            f'仍有一行写完的单规则 @media（应并入 CONSOLIDATED 块）：{leftovers}')

    def test_consolidated_blocks_hold_the_hoisted_rules(self):
        blocks = {}
        for width in ('768', '1200', '1025'):
            marker = f'@media (min-width: {width}px) {{'
            idx = self.no_comments.rfind(marker)
            self.assertNotEqual(idx, -1, f'缺少 {marker} 块')
            blocks[width] = self.no_comments[idx:idx + 900]
        self.assertIn('footer { padding: 32px 0 16px; }', blocks['768'])
        self.assertIn('.project-card-body { padding: 18px 22px; }',
                      blocks['768'])
        self.assertIn('section { padding: 140px 0; }', blocks['1200'])
        self.assertIn('.hamburger { display: none; }', blocks['1025'])

    def test_stadium_grid_override_is_still_the_last_word(self):
        """`.products-grid` goes 3-up at >=1200px; the stadium grid must stay 2."""
        wide = self.no_comments.rfind('@media (min-width: 1200px)')
        block = self.no_comments[wide:wide + 900]
        products = block.index('.products-grid { grid-template-columns: repeat(3')
        stadium = block.index('.stadium-products-grid { grid-template-columns: repeat(2')
        self.assertLess(products, stadium,
                        '1200px 块内 .stadium-products-grid 必须在 .products-grid 之后，'
                        '否则 /stadium-lighting/ 会变三列')
