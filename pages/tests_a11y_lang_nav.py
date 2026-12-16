"""语言菜单 ARIA / 无 JS 移动导航兜底（2026-12-15）。

两处降级缺陷的守卫：

1. `templates/includes/lang_switch.html` 的两个实例（桌面导航 + 移动面板）
   原来没有 `aria-haspopup` / `aria-expanded` / `aria-controls`，点开后焦点
   留在按钮上，Esc 不关闭；桌面实例的 `aria-label` 还是硬编码英文。
2. `templates/base.html` 的汉堡按钮由 JS 绑定且模板里没有 `<noscript>`，而
   compact 导航在 ≤1024px 把 `.nav-links` 整个 `display:none` —— 关闭 JS 后
   除页脚外没有任何导航入口。

断言的层次：
  * 渲染层：两个触发器的 aria-*、`aria-controls` 指向的 id 真实存在且唯一、
    六语 `aria-label` 非英文；base.html 的内联脚本也在渲染结果里，所以
    `aria-expanded` 同步 / 焦点管理 / Esc 回焦都按真实响应断言（本机不跑 JS）；
  * CSS 层：`base.css` 的 no-JS 兜底必须是 `html:not(.js)` 门控的真实规则。
    解析器复用 `tests_contrast_accent`（`_CssSource` / `_blocks`），不另写一套；
  * 渲染结果里的 Contact 入口存在（CSS 只需放开显示即可点到）。
"""

import re

from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from pages.tests_contrast_accent import _CssSource, _blocks

BUTTON_RE = re.compile(r'<button class="lang-switch-btn"[^>]*>')


def _js_block(source, marker):
    """从 `marker` 起按花括号配对切出一个完整的 JS 块（含外层花括号）。"""
    start = source.index(marker)
    depth = 0
    opened = False
    for pos in range(start, len(source)):
        char = source[pos]
        if char == '{':
            depth += 1
            opened = True
        elif char == '}':
            depth -= 1
            if opened and depth == 0:
                return source[start:pos + 1]
    raise AssertionError(f'{marker} 的 JS 块没有闭合')


class LangSwitchAriaMarkupTests(TestCase):
    """渲染层：两个实例都是 disclosure 按钮，label 走 gettext。"""

    def _page(self, url):
        resp = self.client.get(url, HTTP_HOST='localhost')
        self.assertEqual(resp.status_code, 200, f'{url} 渲染失败')
        return resp.content.decode()

    def test_both_triggers_are_disclosures_with_their_own_menu(self):
        html = self._page('/')
        buttons = BUTTON_RE.findall(html)
        self.assertEqual(len(buttons), 2,
                         '语言切换应有桌面导航 + 移动面板两个实例')
        targets = set()
        for tag in buttons:
            self.assertIn('aria-haspopup="true"', tag, tag)
            self.assertIn('aria-expanded="false"', tag, tag)
            self.assertRegex(tag, r'aria-label="[^"]+"')
            match = re.search(r'aria-controls="([^"]+)"', tag)
            self.assertIsNotNone(match, f'触发器缺 aria-controls：{tag}')
            menu_id = match.group(1)
            targets.add(menu_id)
            # 指向的必须是真实存在的语言菜单，而不是随便一个 id
            self.assertRegex(
                html,
                r'<div class="lang-switch-menu" id="%s"' % re.escape(menu_id),
                f'aria-controls="{menu_id}" 没有指向 .lang-switch-menu')
        self.assertEqual(
            len(targets), 2,
            '两个实例的 aria-controls 必须互不相同（页面上 id 不能重复）')

    def test_menu_ids_are_unique_in_the_rendered_page(self):
        html = self._page('/')
        for menu_id in ('langSwitchDesktopMenu', 'langSwitchPanelMenu'):
            found = html.count(f'id="{menu_id}"')
            self.assertEqual(found, 1, f'{menu_id} 出现了 {found} 次')

    def test_current_language_option_is_marked_active(self):
        """渲染层：当前语言项带 `.active`，否则聚焦优先级的 JS 永远取不到。"""
        html = self._page('/fr/')
        menu = html.split('id="langSwitchDesktopMenu"')[1].split('</div>')[0]
        self.assertRegex(
            menu, r'class="lang-switch-option active" data-code="fr"',
            '/fr/ 的语言菜单里没有标记当前语言项（.active）')

    def test_label_is_translated_on_every_locale(self):
        labels = {
            '/': 'Change language',
            '/fr/': 'Changer de langue',
            '/es/': 'Cambiar idioma',
            '/de/': 'Sprache ändern',
            '/ru/': 'Сменить язык',
            '/ar/': 'تغيير اللغة',
        }
        for url, label in labels.items():
            with self.subTest(url=url):
                html = self._page(url)
                buttons = BUTTON_RE.findall(html)
                self.assertEqual(len(buttons), 2, f'{url} 语言实例数量异常')
                for tag in buttons:
                    self.assertIn(
                        f'aria-label="{label}"', tag,
                        f'{url} 的 aria-label 没有走 gettext（期望 {label!r}）')
                if url != '/':
                    self.assertNotIn(
                        'aria-label="Change language"', html,
                        f'{url} 仍输出英文 aria-label（回退成硬编码了）')


class LangSwitchScriptTests(TestCase):
    """脚本层：base.html 的内联脚本就在渲染结果里，按真实响应断言。"""

    def _html(self):
        resp = self.client.get('/', HTTP_HOST='localhost')
        self.assertEqual(resp.status_code, 200)
        return resp.content.decode()

    def test_open_state_is_mirrored_into_aria_expanded(self):
        setter = _js_block(self._html(), 'function setLangMenuState(')
        self.assertIn("langMenu.classList.toggle('open', open);", setter)
        self.assertIn(
            "langBtn.setAttribute('aria-expanded', open ? 'true' : 'false');",
            setter, 'aria-expanded 没有随 .open 同步翻转')

    def test_opening_moves_focus_to_the_current_option(self):
        """打开后焦点落在**当前语言**项上（v1.10.48 反转旧契约）。

        旧行为固定聚焦选项列表的第一个；对 /fr/ 的访客来说键盘要先跳过
        五个无关条目才到当前语言，方向也反了（列表按 LANGUAGES 排序）。
        现在优先 `.lang-switch-option.active`，取不到再回退首个 —— 两个
        分支都要在脚本里，否则没有 active 标记的页面会没有任何焦点转移。
        """
        opener = _js_block(self._html(), 'function openLangMenu(')
        self.assertIn("querySelector('.lang-switch-option.active')", opener,
                      '打开语言菜单时没有优先聚焦当前语言项')
        fallback_index = opener.index("querySelector('.lang-switch-option')")
        self.assertLess(
            opener.index("querySelector('.lang-switch-option.active')"),
            fallback_index,
            'active 分支必须在前 —— 写成 `first || active` 等于没改')
        self.assertIn('current.focus()', opener,
                      '打开语言菜单后焦点仍留在按钮上（未移到选项上）')

    def test_escape_closes_the_menu_and_returns_focus_to_the_button(self):
        handler = _js_block(self._html(), "langMenu.addEventListener('keydown'")
        self.assertIn("e.key === 'Escape'", handler)
        self.assertIn('setLangMenuState(langSwitch, false);', handler)
        self.assertIn('langBtn.focus();', handler,
                      'Esc 关闭后焦点没有还给触发按钮')
        self.assertIn('e.stopPropagation();', handler,
                      'Esc 会冒泡到 document，把整个移动抽屉一起关掉')

    def test_outside_click_resets_the_aria_state_too(self):
        closer = _js_block(self._html(), 'function closeAllLangMenus(')
        self.assertIn('setLangMenuState(sw, false);', closer,
                      '点外部关闭菜单时没有同步 aria-expanded')


class NoJsMobileNavCssTests(SimpleTestCase):
    """CSS 层：≤1024px 的无 JS 兜底必须由 html:not(.js) 门控。"""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.rules = {}
        for ancestors, prelude, body in _blocks(_CssSource().css):
            if ancestors == ('@media (max-width: 1024px)',):
                cls.rules.setdefault(prelude, '')
                cls.rules[prelude] += body

    def _decl(self, selector, prop):
        body = self.rules.get(selector)
        self.assertIsNotNone(
            body, f'@media (max-width: 1024px) 里找不到 {selector} 规则')
        match = re.search(r'(?<![\w-])' + prop + r'\s*:\s*([^;]+);', body)
        self.assertIsNotNone(match, f'{selector} 缺 {prop} 声明')
        return match.group(1).strip()

    def test_the_js_contract_is_unchanged(self):
        """带 JS：compact 导航仍然只有 brand + 汉堡，视觉逐像素不变。"""
        self.assertEqual(self._decl('.nav-links', 'display'), 'none')
        self.assertEqual(self._decl('.nav-actions', 'display'), 'none')

    def test_nav_links_become_a_wrapping_row_without_js(self):
        self.assertEqual(self._decl('html:not(.js) .nav-links', 'display'),
                         'flex')
        self.assertEqual(self._decl('html:not(.js) .nav-links', 'flex-wrap'),
                         'wrap')
        self.assertEqual(self._decl('html:not(.js) .nav-links', 'width'),
                         '100%')

    def test_contact_becomes_reachable_without_js(self):
        self.assertEqual(
            self._decl('html:not(.js) .nav-links .nav-item-contact', 'display'),
            'block', 'Contact 仍被 display:none，无 JS 时到不了联系页')

    def test_the_dead_hamburger_is_hidden_without_js(self):
        self.assertEqual(self._decl('html:not(.js) .hamburger', 'display'),
                         'none', '无 JS 时汉堡按钮点了没反应，不应继续展示')


class NoJsMobileNavMarkupTests(TestCase):
    """渲染层：桌面 `.nav-links` 里确实带着 Contact 入口（CSS 只需放开显示）。"""

    def test_desktop_nav_list_contains_the_contact_link(self):
        html = self.client.get('/', HTTP_HOST='localhost').content.decode()
        desktop = html.split('class="nav-links"')[1].split('</ul>')[0]
        self.assertIn('class="nav-item-contact"', desktop)
        self.assertIn(f'href="{reverse("contact")}"', desktop)
