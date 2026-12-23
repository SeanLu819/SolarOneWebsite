"""暗色主题「`--accent` 作前景色」对比度守卫（2026-12-15）。

`--accent` 是**填充色**：白字压在它上面是 5.46:1，但当它自己当前景（正文链接、
hover 态、图标）时只有 3.05:1（`--bg`）/ 2.84:1（`--bg-soft`），暗色主题下过不了
WCAG 1.4.3（正文 4.5:1）与 1.4.11（非文字 3:1）。文字一律用 `--accent-text`
（暗色 `#5B9EE0`，`color-mix` 版本更亮），浅色主题的 `--accent-text` 回落到
`--accent`（6.7:1，本来就达标）。

本模块不写死颜色：token 值、@supports 里的 `color-mix` 派生、每条规则的声明
全部从 `static/css/base.css` 现场解析，再算 WCAG 相对亮度比。所以 admin 换品牌
色（`--accent-brand`）后守卫仍按线上真实颜色判定，而不是按某个快照。

范围说明：`AccentForegroundContrastTests` / `AccentAsTextAllowlistTests` 只扫
`base.css`；模板内联样式的 hover 态与浅色主题的深色 footer 由
`TemplateContrastTests` 覆盖（2026-12-15 收口：contact 的 submit / 链接 hover、
product_detail 的 `.detail-btn-primary:hover`、`[data-theme="light"]
.footer-brand-name` 落在 `#111827` 深底上）。footer 三个选择器仍只按暗色面
（`footer{background: var(--bg)}`）校验，浅色深底另由
`test_light_footer_brand_name_is_readable_on_the_dark_footer` 钉住。
"""

import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase, TestCase

CSS_PATH = Path(settings.BASE_DIR) / 'static/css/base.css'


# ---------------------------------------------------------------- CSS 解析 ---
def _blocks(css):
    """逐个产出 `(祖先 prelude 元组, 本块 prelude, 块体)`。

    只按花括号扫描，够本模块用（base.css 是手写的单层 + @media/@supports 嵌套）。
    """
    stack, buf = [], []
    for ch in css:
        if ch == '{':
            stack.append(''.join(buf).strip())
            buf = []
        elif ch == '}':
            body = ''.join(buf)
            buf = []
            prelude = stack.pop() if stack else ''
            yield tuple(stack), prelude, body
        else:
            buf.append(ch)


_SUPPORTS = '@supports (color: color-mix'
_COLOR = r'(?:#[0-9A-Fa-f]{3,8}|transparent|var\(--[A-Za-z0-9-]+(?:\s*,\s*[^()]+)?\))'
_MIX_RE = re.compile(
    r'color-mix\(\s*in srgb\s*,\s*(' + _COLOR + r')(?:\s+([\d.]+)%)?\s*,\s*'
    r'(' + _COLOR + r')(?:\s+([\d.]+)%)?\s*\)')
_VAR_RE = re.compile(r'var\(\s*(--[A-Za-z0-9-]+)\s*(?:,\s*(.+))?\)', re.S)


def _parse_color(text):
    text = text.strip().lower()
    if text == 'transparent':
        return (0.0, 0.0, 0.0, 0.0)
    if text.startswith('#'):
        digits = text[1:]
        if len(digits) == 3:
            digits = ''.join(c * 2 for c in digits)
        if len(digits) == 6:
            return (int(digits[0:2], 16), int(digits[2:4], 16),
                    int(digits[4:6], 16), 1.0)
    raise AssertionError(f'无法解析的颜色字面量: {text!r}')


def _mix(c1, p1, c2, p2):
    """`color-mix(in srgb, …)`：gamma 编码 sRGB 通道按 alpha 预乘加权。"""
    total = p1 + p2
    a1 = c1[3] * p1 / total
    a2 = c2[3] * p2 / total
    alpha = a1 + a2
    if alpha == 0:
        return (0.0, 0.0, 0.0, 0.0)
    return tuple((c1[i] * a1 + c2[i] * a2) / alpha for i in range(3)) + (alpha,)


def _over(fg, bg):
    a = fg[3]
    return tuple(fg[i] * a + bg[i] * (1 - a) for i in range(3)) + (1.0,)


def _lin(channel):
    c = channel / 255.0
    return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4


def _luminance(color):
    return (0.2126 * _lin(color[0]) + 0.7152 * _lin(color[1])
            + 0.0722 * _lin(color[2]))


def _contrast(fg, bg):
    fg = _over(fg, bg)
    hi, lo = sorted((_luminance(fg), _luminance(bg)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def _hex(color):
    return '#%02X%02X%02X' % tuple(int(round(c)) for c in color[:3])


class _TokenResolver:
    """按 `:root` / `[data-theme="light"]` + @supports 覆盖解析 token。"""

    def __init__(self, css):
        self.dark, self.light = {}, {}
        for ancestors, prelude, body in _blocks(css):
            if prelude == ':root':
                table = self.dark
            elif prelude == '[data-theme="light"]':
                table = self.light
            else:
                continue
            # 只吃顶层声明与 @supports 的直接子块；@media 里的 :root
            # （移动端字号重算）不得污染颜色 token。
            if ancestors and not (len(ancestors) == 1
                                  and ancestors[0].startswith(_SUPPORTS)):
                continue
            for name, value in re.findall(
                    r'(--[A-Za-z0-9-]+)\s*:\s*([^;]+);', body):
                table[name] = value.strip()

    def _raw(self, token, theme):
        table = self.light if theme == 'light' else self.dark
        return table.get(token) or self.dark.get(token)

    def color(self, token, theme):
        raw = self._raw(token, theme)
        if raw is None:
            raise AssertionError(f'{token} 在 base.css 里没有声明')
        return self._eval(raw, theme, (token,))

    def _eval(self, raw, theme, seen):
        raw = raw.strip()
        match = _VAR_RE.fullmatch(raw)
        if match:
            name, fallback = match.group(1), match.group(2)
            self_value = self._raw(name, theme)
            if self_value is None:
                if fallback is None:
                    raise AssertionError(f'{name} 未声明且 var() 没有回退值')
                self_value = fallback
            if name in seen:
                raise AssertionError(f'var() 循环引用: {" -> ".join(seen + (name,))}')
            return self._eval(self_value, theme, seen + (name,))
        match = _MIX_RE.fullmatch(raw)
        if match:
            p1 = float(match.group(2)) if match.group(2) else None
            p2 = float(match.group(4)) if match.group(4) else None
            if p1 is None and p2 is None:
                p1 = p2 = 50.0
            elif p1 is None:
                p1 = 100.0 - p2
            elif p2 is None:
                p2 = 100.0 - p1
            return _mix(self._eval(match.group(1), theme, seen), p1,
                        self._eval(match.group(3), theme, seen), p2)
        return _parse_color(raw)


class _CssSource:
    """`base.css` 的规则查询：按选择器取最后一条声明（层叠后者生效）。"""

    def __init__(self):
        raw = CSS_PATH.read_text(encoding='utf-8')
        self.css = re.sub(r'/\*.*?\*/', '', raw, flags=re.S)
        self.tokens = _TokenResolver(self.css)

    def declaration(self, selector, prop):
        found = None
        for _ancestors, prelude, body in _blocks(self.css):
            if prelude != selector:
                continue
            for value in re.findall(
                    r'(?<![\w-])' + prop + r'\s*:\s*([^;]+);', body):
                found = value.strip()
        return found


class AccentForegroundContrastTests(SimpleTestCase):
    """8 处暗色缺陷 + 同批扫出的同源缺陷：前景色必须过 AA / 非文字 3:1。"""

    #: (选择器, 前景属性, 背景 token, 门槛, 主题, 说明)
    TARGETS = (
        ('.link-accent', 'color', '--bg', 4.5, ('dark', 'light'),
         '正文链接（17px/400）'),
        ('.contact-info-value--accent', 'color', '--bg', 4.5,
         ('dark', 'light'), '联系信息（14.4px）'),
        ('.nav-links a:hover', 'color', '--bg', 4.5, ('dark', 'light'),
         '导航 hover（17px/600）'),
        ('.nav-cta:hover', 'color', '--bg', 4.5, ('dark', 'light'),
         '导航 CTA hover（12px）'),
        ('.mobile-panel-links a:hover', 'color', '--bg', 4.5,
         ('dark', 'light'), '移动抽屉 hover（18px/500，不算大字）'),
        ('.footer-list a:hover', 'color', '--bg', 4.5, ('dark',),
         '页脚链接 hover（14px）'),
        ('.footer-brand-name', 'color', '--bg', 4.5, ('dark',),
         '页脚品牌名（clamp 下限 22px/500，不算大字）'),
        ('.footer-legal a:hover', 'color', '--bg', 4.5, ('dark',),
         '页脚法务链接 hover（11px）'),
        (':is(.stadium-faq, .project-faq) .detail-faq-q::after', 'color',
         '--bg-soft', 3.0, ('dark', 'light'), 'FAQ 折叠 “+” 图标（非文字）'),
    )

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.source = _CssSource()

    def test_foregrounds_clear_their_threshold(self):
        for selector, prop, bg_token, threshold, themes, note in self.TARGETS:
            raw = self.source.declaration(selector, prop)
            self.assertIsNotNone(
                raw, f'base.css 里找不到 {selector} 的 {prop} 声明')
            self.assertNotEqual(
                raw, 'var(--accent)',
                f'{selector} 又用 `var(--accent)` 作前景色（{note}）：'
                f'改用 `var(--accent-text)`')
            for theme in themes:
                with self.subTest(selector=selector, theme=theme):
                    fg = self.source.tokens._eval(raw, theme, ())
                    bg = self.source.tokens.color(bg_token, theme)
                    ratio = _contrast(fg, bg)
                    self.assertGreaterEqual(
                        round(ratio, 2), threshold,
                        f'{selector}（{note}，{theme}）前景 {_hex(fg)} 落在 '
                        f'{bg_token} {_hex(bg)} 上只有 {ratio:.2f}:1，'
                        f'低于 {threshold}:1')

    def test_primary_button_hover_label_stays_readable(self):
        """`.btn-primary:hover` 底色压深后，白字仍需 ≥4.5:1。"""
        label = self.source.declaration('.btn-primary', 'color')
        hover_bg = self.source.declaration('.btn-primary:hover', 'background')
        self.assertIsNotNone(label, '.btn-primary 缺 color 声明')
        self.assertIsNotNone(hover_bg, '.btn-primary:hover 缺 background 声明')
        for theme in ('dark', 'light'):
            with self.subTest(theme=theme):
                fg = self.source.tokens._eval(label, theme, ())
                bg = self.source.tokens._eval(hover_bg, theme, ())
                ratio = _contrast(fg, bg)
                self.assertGreaterEqual(
                    round(ratio, 2), 4.5,
                    f'.btn-primary:hover（{theme}）底色 {_hex(bg)} 上白字只有 '
                    f'{ratio:.2f}:1，低于 4.5:1 —— hover 底色应取 '
                    f'`var(--accent-deep)`（accent −25% 黑）而不是提亮的 '
                    f'`var(--accent-hover)`')

    def test_light_theme_accent_text_is_not_a_regression(self):
        """浅色主题 `--accent-text` 必须仍等于 `--accent`（6.7:1 达标）。"""
        light_text = self.source.tokens.color('--accent-text', 'light')
        light_accent = self.source.tokens.color('--accent', 'light')
        self.assertEqual(
            _hex(light_text), _hex(light_accent),
            '浅色主题 --accent-text 被改成了别的颜色（本批不应改浅色语义）')
        self.assertGreaterEqual(
            round(_contrast(light_text, self.source.tokens.color('--bg', 'light')), 2),
            4.5, '浅色主题 --accent 作正文已不足 4.5:1')


class AccentAsTextAllowlistTests(SimpleTestCase):
    """`color: var(--accent)` 的白名单：只减不增。

    清单里只剩「非文字图标」与「大字」两类 —— 它们按 1.4.11 的 3:1 门槛本来就
    达标（3.05:1）。任何新增条目都会让本测试变红：要么改用 `--accent-text`，
    要么在清单里写明为什么它不属于文字对比度。
    """

    ALLOWED = {
        # 18×18 描边图标，非文字（1.4.11 门槛 3:1，--bg 上 3.05:1）
        '.theme-toggle:hover svg': '图标',
        # 20px/700 = 大字（AA 大字门槛 3:1，--bg 上 3.05:1）
        '.nav-brand .brand-wordmark': '大字',
        # 1.6rem/700（25.6px）统计数字 = 大字
        '.about-stat-circle-value': '大字',
    }

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.css = re.sub(r'/\*.*?\*/', '',
                         CSS_PATH.read_text(encoding='utf-8'), flags=re.S)

    def _plain_accent_text_sites(self):
        sites = set()
        for _ancestors, prelude, body in _blocks(self.css):
            if re.search(r'(?<![\w-])color\s*:\s*var\(--accent\)\s*;', body):
                sites.add(prelude)
        return sites

    def test_allowlist_is_exact(self):
        sites = self._plain_accent_text_sites()
        new = sorted(sites - set(self.ALLOWED))
        self.assertEqual(
            new, [],
            '这些选择器又拿 `var(--accent)` 当前景色了（3.05:1）：'
            + '、'.join(new) + ' —— 文字请用 `var(--accent-text)`；'
            '确属大字/图标才可登记进 ALLOWED 并写明理由')
        stale = sorted(set(self.ALLOWED) - sites)
        self.assertEqual(
            stale, [],
            '这些选择器已不再用 `var(--accent)` 作前景色，请从 ALLOWED 删除'
            '（清单只减不增）：' + '、'.join(stale))


# ---------------------------------------- 模板内联 CSS（2026-12-15 收口） ----
def _inline_css(html):
    """取页面渲染结果里所有 `<style>` 的内容（Django 标签里的花括号会干扰扫描）。"""
    return '\n'.join(re.findall(r'<style[^>]*>(.*?)</style>', html, re.S))


def _template_declaration(html, selector, prop):
    """同 `_CssSource.declaration`，但作用于渲染出的内联样式；返回最后一条声明。"""
    css = re.sub(r'/\*.*?\*/', '', _inline_css(html), flags=re.S)
    found = None
    for _ancestors, prelude, body in _blocks(css):
        if prelude != selector:
            continue
        for value in re.findall(
                r'(?<![\w-])' + prop + r'\s*:\s*([^;]+);', body):
            found = re.sub(r'\s*!important\s*$', '', value.strip())
    return found


class TemplateContrastTests(TestCase):
    """上一批「已发现、因跨模板未动」的四处残留（2026-12-15 收口）。

    全部复用本模块的解析器：token 表来自 base.css（含 @supports 的
    `color-mix` 派生），模板声明从**渲染后的 `<style>`** 里取，所以 admin
    换品牌色后这里仍按线上真实颜色判定；也不依赖「模板源码里有这行」。
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.source = _CssSource()
        cls.tokens = cls.source.tokens

    def _html(self, path):
        resp = self.client.get(path, HTTP_HOST='localhost')
        self.assertEqual(resp.status_code, 200, path)
        return resp.content.decode()

    def _decl(self, html, selector, prop):
        raw = _template_declaration(html, selector, prop)
        self.assertIsNotNone(raw, f'渲染结果里找不到 {selector} 的 {prop}')
        return raw

    def _ratio(self, fg_raw, bg_raw, theme):
        return _contrast(self.tokens._eval(fg_raw, theme, ()),
                         self.tokens._eval(bg_raw, theme, ()))

    def test_contact_submit_hover_keeps_the_white_label_readable(self):
        """submit hover 底色：--accent-hover 上白字 4.13 → --accent-deep。"""
        html = self._html('/contact/')
        label = self.source.declaration('.contact-submit', 'color')
        hover_bg = self._decl(
            html, 'button[type="submit"]:hover', 'background')
        self.assertIsNotNone(label, '.contact-submit 缺 color 声明')
        for theme in ('dark', 'light'):
            with self.subTest(theme=theme):
                ratio = self._ratio(label, hover_bg, theme)
                self.assertGreaterEqual(
                    round(ratio, 2), 4.5,
                    f'contact submit:hover（{theme}）白字落在 {hover_bg} 上只有 '
                    f'{ratio:.2f}:1 —— 请取 `var(--accent-deep)`')

    def test_contact_link_hovers_clear_aa(self):
        """两个链接 hover：--accent-hover 4.02 / --accent 3.05 → --accent-text。"""
        html = self._html('/contact/')
        targets = (
            ('a[href^="https://www.solar-one"]:hover', '站内 https 链接 hover'),
            ('a[href^="mailto"]:hover, a[href^="tel"]:hover', 'mailto/tel hover'),
        )
        for selector, note in targets:
            raw = self._decl(html, selector, 'color')
            for theme in ('dark', 'light'):
                with self.subTest(selector=selector, theme=theme):
                    ratio = self._ratio(raw, 'var(--bg)', theme)
                    self.assertGreaterEqual(
                        round(ratio, 2), 4.5,
                        f'{note}（{theme}）{raw} 在 --bg 上只有 {ratio:.2f}:1')

    def test_product_detail_primary_hover_keeps_the_white_label_readable(self):
        html = self._html('/products/fl6m/')
        label = self._decl(html, '.detail-btn-primary', 'color')
        hover_bg = self._decl(html, '.detail-btn-primary:hover', 'background')
        self.assertNotIn(
            '--accent-hover', hover_bg,
            '.detail-btn-primary:hover 又用回提亮的 --accent-hover（白字 4.13:1）')
        for theme in ('dark', 'light'):
            with self.subTest(theme=theme):
                ratio = self._ratio(label, hover_bg, theme)
                self.assertGreaterEqual(
                    round(ratio, 2), 4.5,
                    f'.detail-btn-primary:hover（{theme}）白字落在 {hover_bg} 上只有 '
                    f'{ratio:.2f}:1 —— 请取 `var(--accent-deep)`')

    def test_light_footer_brand_name_is_readable_on_the_dark_footer(self):
        """浅色主题 footer 是 #111827 深色面：品牌名必须用亮一档的浅蓝。"""
        fg_raw = self.source.declaration(
            '[data-theme="light"] .footer-brand-name', 'color')
        footer_bg = self.source.declaration(
            '[data-theme="light"] footer', 'background')
        self.assertIsNotNone(
            fg_raw, '缺少 [data-theme="light"] .footer-brand-name 的 color 覆盖')
        self.assertIsNotNone(
            footer_bg, '缺少 [data-theme="light"] footer 的 background')
        bg = _parse_color(footer_bg)
        fg = self.tokens._eval(fg_raw, 'light', ())
        ratio = _contrast(fg, bg)
        self.assertGreaterEqual(
            round(ratio, 2), 4.5,
            f'浅色主题 footer 品牌名 {_hex(fg)} 落在 {_hex(bg)} 上只有 '
            f'{ratio:.2f}:1 —— 深底需要 accent +40% 白的派生（不新增色系）')

    def test_retired_accent_hover_token_is_gone(self):
        """--accent-hover 已是死 token：渲染结果里不得再有消费点。"""
        for path in ('/contact/', '/products/fl6m/'):
            html = self._html(path)
            self.assertNotIn(
                'var(--accent-hover)', html,
                f'{path} 仍在消费已删除的 --accent-hover')


class FooterSocialBadgeTests(SimpleTestCase):
    """footer 社媒图标为红色圆形徽章 + 白色图标（深浅两主题共用）。"""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # CSS 无浏览器渲染入口；复用已解析的规则，不新增 read_text 源码断言。
        raw = CSS_PATH.open(encoding='utf-8').read()
        cls.css = re.sub(r'/\*.*?\*/', '', raw, flags=re.S)
        cls.rules = {prelude: body for _a, prelude, body in _blocks(cls.css)}

    def _decl(self, selector, prop):
        body = self.rules.get(selector, '')
        match = re.search(rf'(?<![\w-]){prop}\s*:\s*([^;]+);', body)
        return match.group(1).strip() if match else None

    def test_base_badge_is_red_circle_with_white_icon(self):
        self.assertEqual(self._decl('.footer-social a', 'border-radius'), '50%')
        self.assertEqual(
            self._decl('.footer-social a', 'color').upper(), '#FFFFFF')
        bg = _parse_color(self._decl('.footer-social a', 'background'))
        r, g, b = bg[:3]
        self.assertTrue(
            r > 2 * g and r > 2 * b,
            f'footer 社媒底色 {_hex(bg)} 不是红色系')
        self.assertGreaterEqual(
            round(_contrast(_parse_color('#FFFFFF'), bg), 2), 4.5,
            f'白色图标压在 {_hex(bg)} 上不足 4.5:1')

    def test_hover_stays_red_and_readable(self):
        bg = _parse_color(self._decl('.footer-social a:hover', 'background'))
        r, g, b = bg[:3]
        self.assertTrue(r > 2 * g and r > 2 * b)
        self.assertGreaterEqual(
            round(_contrast(_parse_color('#FFFFFF'), bg), 2), 4.5,
            f'hover 态 {_hex(bg)} 上白色图标不足 4.5:1')

    def test_light_theme_does_not_override_badge_colours(self):
        overrides = [
            prelude for prelude in self.rules
            if prelude.startswith('[data-theme="light"] .footer-social')
            and re.search(r'(?:color|background)\s*:', self.rules[prelude])]
        self.assertEqual(
            overrides, [],
            f'浅色主题覆盖会把红色圆形徽章冲掉：{overrides}')
