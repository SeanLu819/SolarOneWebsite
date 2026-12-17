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
   close, and Escape to close it. v1.10.48: ``aria-modal`` also has to be
   *enforced* — the rest of the page goes ``inert`` while the banner is open
   (same treatment the mobile drawer already had), otherwise Tab walks straight
   out of a "modal" dialog.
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
        # v1.10.48: 打开序列插入了一步「背景 inert」，焦点仍在之后进入 —— 顺序
        # 由 test_background_goes_inert_while_the_banner_is_open 单独钉住。
        self.assertRegex(
            self.src,
            r"banner\.style\.display = 'block';\s*\n\s*setBannerBackgroundInert\(true\);\s*\n\s*banner\.focus\(\);",
            '打开横幅时必须把焦点移入（否则键盘用户仍在页面背后）')

    def test_focus_returns_to_the_previously_focused_element(self):
        self.assertIn('document.activeElement', self.src,
                      '关闭前必须记住原来的焦点位置')
        self.assertRegex(
            self.src,
            r'previouslyFocused\.focus\(\)',
            '关闭后必须把焦点归还给原来的元素')

    def test_background_goes_inert_while_the_banner_is_open(self):
        """aria-modal 必须真的生效：打开时背景 inert，关闭时解除。

        只标 aria-modal 不标 inert 时，Tab 仍会走到横幅背后的整页内容
        （移动面板 N-17 早已这样处理，cookie 横幅是漏掉的那一半）。
        """
        cookie_js = self.src.split("var banner = document.getElementById('cookie-banner')",
                                   1)[1]
        self.assertIn("setAttribute('inert'", cookie_js,
                      'cookie 横幅打开时没有把背景置为 inert')
        self.assertIn("removeAttribute('inert'", cookie_js,
                      '关闭横幅后没有解除背景的 inert（整页会永久不可交互）')
        # 横幅自己不能被 inert，否则接受/拒绝按钮点不到
        self.assertRegex(
            cookie_js, r'if \(el === banner\) continue;',
            'inert 循环必须跳过横幅自身，否则横幅内的按钮全部失效')
        # 打开路径：先设 inert 再把焦点移入
        open_block = cookie_js.split("banner.style.display = 'block';", 1)[1]
        self.assertLess(
            open_block.index('setBannerBackgroundInert(true)'),
            open_block.index('banner.focus()'),
            '先移焦点再置 inert 会让焦点落在刚被 inert 的元素上')
        # 关闭路径：finish() 里解除
        finish_block = cookie_js.split('function finish(value)', 1)[1].split('document.getElementById', 1)[0]
        self.assertIn('setBannerBackgroundInert(false)', finish_block,
                      'finish() 没有解除 inert，接受/拒绝后页面仍不可交互')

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
    """base.css structural invariants: media blocks on the N-31 whitelist.

    The RTL glyph check at the bottom rides along because this class already
    holds the comment-stripped CSS text — adding a second reader for one
    assertion would grow ``tests_readtext_baseline`` (frozen at 145), which is
    the whole point of that guard.
    """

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

    def test_rtl_shifts_the_primary_cta_arrow(self):
        """2026-12-16: ``.btn-primary`` 的尾箭头是方向字形，阿语站必须指左。

        随项目详情页 CTA 引入（第一处每个语种都会渲染的 ``.btn-primary``），
        但修在组件层 —— 箭头属于按钮，不属于某个页面。反例：删掉
        ``[dir="rtl"]`` 那条规则后，/ar/ 上的按钮仍指向右（读反方向）。
        """
        base = re.search(r'\.btn-primary::after\s*\{[^}]*\}', self.no_comments)
        self.assertIsNotNone(base, '.btn-primary::after 规则缺失')
        self.assertIn("content: '\\2192'", base.group(0),
                      'LTR 的尾箭头不再是 →')
        rtl = re.search(r'\[dir="rtl"\]\s*\.btn-primary::after\s*\{[^}]*\}',
                        self.no_comments)
        self.assertIsNotNone(
            rtl, '阿语站缺 .btn-primary::after 镜像规则：箭头仍指右')
        self.assertIn("content: '\\2190'", rtl.group(0),
                      '阿语站的尾箭头没有镜像成 ←')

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

    def test_stadium_table_headers_follow_the_writing_direction(self):
        """2026-12-18: RTL 下表头必须贴单元格的起始边，不能钉在物理左侧。

        ``text-align: left`` 在 ``[dir="rtl"]`` 下与单元格的默认右对齐相反：
        /ar/ 的表头贴物理左边，而 td 从右边开始，两者错开。``start`` 在两种
        方向下都等于「起始边」，因此不需要再加一条 ``[dir="rtl"]`` 覆盖。
        """
        base = re.search(
            r'\.stadium-selection-table th\s*\{[^}]*\}', self.no_comments)
        self.assertIsNotNone(
            base, '.stadium-selection-table th 规则缺失')
        rule = base.group(0)
        self.assertIn(
            'text-align: start', rule,
            '表头必须用随方向的逻辑值 start（RTL 下才能和 td 对齐）')
        self.assertNotRegex(
            rule, r'text-align:\s*(?:left|right)',
            '表头又回到了物理方向；RTL 下会与单元格起始边错开')
