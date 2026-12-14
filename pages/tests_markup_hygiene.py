"""Markup hygiene guards (P2, 2026-12-14).

Three classes of latent breakage that no existing guard covered:

1. **Undefined design token in a template.** ``var(--typo)`` fails silently:
   the declaration is dropped (IACVT) and the element falls back to whatever
   the cascade gives it. Nothing in the test suite noticed, because the page
   still renders 200.
2. **Two-way class/CSS drift.** A class renamed in markup but not in CSS (or
   the reverse) leaves either dead rules (nothing can match them) or unstyled
   markup (looks half-built). Both survive every rendered-HTML assertion.
3. **Duplicated / half-linked markup.** The sidebar tree lived in five
   templates; product cards only linked the image. Both are covered here.

The class check has one legitimate exception list: classes that are pure DOM
hooks (a JS query target, or a wrapper whose geometry comes from the parent
grid / an inline ``style`` attribute). They are frozen below, like
``KNOWN_UNTRANSLATED`` — the list may only shrink.
"""

import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase, TestCase

TEMPLATES_DIR = Path(settings.BASE_DIR, 'templates')
BASE_CSS_PATH = Path(settings.BASE_DIR, 'static', 'css', 'base.css')

_COMMENT_RE = re.compile(r'/\*.*?\*/', re.S)
_TEMPLATE_TAG_RE = re.compile(r'\{%.*?%\}|\{\{.*?\}\}', re.S)
#: Innermost CSS rules only — neither group can contain a brace, so an
#: enclosing @media / @supports is stepped over.
_RULE_RE = re.compile(r'([^{}]*?)\{([^{}]*)\}', re.S)
_STYLE_BLOCK_RE = re.compile(r'<style[^>]*>(.*?)</style>', re.S)

#: Classes that intentionally carry no CSS rule. Every entry must say why;
#: a renamed/removed class has to be removed from here as well.
UNSTYLED_HOOKS = {
    # ---- 结构性包裹（几何来自父级 grid / 子元素 inline style） ----
    'page-with-sidebar': 'section wrapper; padding lives in the inline style',
    'sidebar-content': 'grid column of .sidebar-layout',
    'sidebar-content-header': 'wrapper, typography comes from its children',
    'sidebar-nav-group': 'flex child of .sidebar-nav-list (gap spaces it)',
    'detail-content': 'grid column of .sidebar-layout',
    'detail-hero': 'wrapper, every visible child is styled inline',
    'detail-info-left': 'grid child, no own geometry',
    'detail-info-right': 'grid child, no own geometry',
    'about-story-image': 'grid child of .about-story-grid',
    'footer-brand-block': 'wrapper, children carry the typography',
    'news-detail-article': 'wrapper, children carry the typography',
    'news-related--cross': 'BEM modifier; children are styled individually',
    'lang-switch-current': 'span inheriting .lang-switch-btn typography',
    'panel-action': 'drawer stacking hook; .panel-actions styles the parent',
    'hero-carousel': 'block hook; base.html binds [data-carousel], the track is styled',
    # ---- 逐个元素带 inline style 的分页器 ----
    'pagination-wrap': 'flex box declared inline on the element',
    'pagination-btn': 'every instance carries its inline style',
    'pagination-current': 'every instance carries its inline style',
    # ---- JS 图标开关（display 由 base.html 脚本切换） ----
    'theme-icon-sun': 'JS toggles display on it',
    'theme-icon-moon': 'JS toggles display on it',
}


def _template_files():
    """Every template (public + admin), relative to ``templates/``."""
    return sorted(
        (p.relative_to(TEMPLATES_DIR).as_posix(), p)
        for p in TEMPLATES_DIR.rglob('*.html')
    )


def _strip_comments(css: str) -> str:
    return _COMMENT_RE.sub(' ', css)


def _style_blocks(src: str) -> str:
    return '\n'.join(m.group(1) for m in _STYLE_BLOCK_RE.finditer(src))


def _selector_classes(selector: str):
    """Class tokens of a selector, with attribute selectors / strings removed.

    Without the two substitutions an attribute selector such as
    ``a[href^="https://www.solar-one"]`` yields a phantom ``solar-one`` class.
    """
    selector = re.sub(r'\[[^\]]*\]', ' ', selector)
    selector = re.sub(r'"[^"]*"|\'[^\']*\'', ' ', selector)
    return set(re.findall(r'\.(-?[A-Za-z_][A-Za-z0-9_-]*)', selector))


def _declared_classes():
    """class -> set of files declaring a rule for it (base.css + template CSS).

    ``static/admin/css/admin_overrides_v2.css`` is deliberately excluded: it
    styles markup Django's own admin templates generate (``field-*``,
    ``form-row``, ``submit-row``, ``translation-lang``…), which never appears in
    this repository. Including it would force a permanent allowlist of Django
    internals and would not protect anything we own.
    """
    corpus = {
        'static/css/base.css': _strip_comments(
            BASE_CSS_PATH.read_text(encoding='utf-8')),
    }
    for rel, path in _template_files():
        block = _style_blocks(path.read_text(encoding='utf-8'))
        if block.strip():
            corpus[rel] = _strip_comments(block)

    declared = {}
    for name, css in corpus.items():
        for selector, _body in _RULE_RE.findall(css):
            if selector.strip().startswith('@'):
                continue
            for cls in _selector_classes(selector):
                declared.setdefault(cls, set()).add(name)
    return declared


def _markup_classes(src: str):
    """Class tokens written in class="..." attributes (template tags stripped)."""
    found = set()
    for m in re.finditer(r'class="([^"]*)"', src):
        raw = _TEMPLATE_TAG_RE.sub(' ', m.group(1))
        found.update(raw.split())
    return found


def _script_class_refs(src: str):
    """Class names referenced from inline JS (query targets / classList)."""
    found = set()
    for m in re.finditer(
            r"classList\.(?:add|remove|toggle|contains)\(\s*['\"]([^'\"]+)['\"]",
            src):
        found.update(t for t in m.group(1).split() if t)
    for m in re.finditer(
            r'(?:querySelector|querySelectorAll|closest|matches)\(\s*'
            r'[\'"]([^\'"]+)[\'"]', src):
        found.update(re.findall(r'\.(-?[A-Za-z_][A-Za-z0-9_-]*)', m.group(1)))
    for m in re.finditer(
            r'getElementsByClassName\(\s*[\'"]([^\'"]+)[\'"]', src):
        found.update(t for t in m.group(1).split() if t)
    return found


def _used_classes():
    """class -> set of templates that reference it (markup or inline JS)."""
    used = {}
    for rel, path in _template_files():
        src = path.read_text(encoding='utf-8')
        for cls in _markup_classes(src) | _script_class_refs(src):
            used.setdefault(cls, set()).add(rel)
    return used


def _declared_variables():
    """Custom properties declared in a :root / theme / @supports block."""
    declared = set()

    def collect(css):
        for selector, body in _RULE_RE.findall(css):
            sel = selector.strip()
            if ':root' in sel or '[data-theme' in sel:
                declared.update(re.findall(r'(--[A-Za-z0-9_-]+)\s*:', body))

    collect(_strip_comments(BASE_CSS_PATH.read_text(encoding='utf-8')))
    # base.html owns the critical-CSS :root and the admin-injected :root.
    collect(_strip_comments(_style_blocks(
        Path(TEMPLATES_DIR, 'base.html').read_text(encoding='utf-8'))))
    # Page-scoped custom properties (none today, but a legitimate place for them).
    for _rel, path in _template_files():
        if path.name == 'base.html':
            continue
        collect(_strip_comments(_style_blocks(path.read_text(encoding='utf-8'))))
    return declared


class TemplateCssTokenTests(SimpleTestCase):
    """Every var(--x) used in a template must resolve to a declared token."""

    def test_every_template_var_is_declared(self):
        declared = _declared_variables()
        offenders = {}
        for rel, path in _template_files():
            src = path.read_text(encoding='utf-8')
            for name in set(re.findall(r'var\(\s*(--[A-Za-z0-9_-]+)', src)):
                if name not in declared:
                    offenders.setdefault(name, set()).add(rel)

        self.assertEqual(
            {k: sorted(v) for k, v in offenders.items()}, {},
            '模板引用了未声明的 CSS 变量（浏览器会静默丢弃该声明）：'
            f'{ {k: sorted(v) for k, v in offenders.items()} }')

    def test_the_token_corpus_is_not_empty(self):
        # A broken extractor would make the guard above pass vacuously.
        declared = _declared_variables()
        for token in ('--bg', '--accent', '--ff-body', '--fs-hero-title'):
            self.assertIn(token, declared, f'{token} 未被识别为已声明的 token')


class TemplateClassCssParityTests(SimpleTestCase):
    """Class selectors and template class attributes must match both ways."""

    def test_no_css_rule_is_dead(self):
        declared = _declared_classes()
        used = _used_classes()
        dead = {
            cls: sorted(where)
            for cls, where in declared.items()
            if cls not in used
        }
        self.assertEqual(
            dead, {},
            'CSS 里存在没有任何模板/脚本引用的死类（永远匹配不到元素）：'
            f'{dead}')

    def test_no_template_class_is_unstyled(self):
        declared = _declared_classes()
        used = _used_classes()
        missing = {
            cls: sorted(where)
            for cls, where in used.items()
            if cls not in declared and cls not in UNSTYLED_HOOKS
        }
        self.assertEqual(
            missing, {},
            '模板使用了没有任何 CSS 规则的 class（新增类请补样式，'
            '或确属 DOM 钩子则登记进 UNSTYLED_HOOKS）：'
            f'{missing}')

    def test_unstyled_hook_list_only_shrinks(self):
        """A stale allowlist entry would hide a genuinely new unstyled class."""
        used = _used_classes()
        stale = sorted(cls for cls in UNSTYLED_HOOKS if cls not in used)
        self.assertEqual(
            stale, [],
            f'UNSTYLED_HOOKS 里的条目已不在任何模板中出现，应删除：{stale}')


class SharedSidebarIncludeTests(TestCase):
    """The sidebar tree must exist once per family, not once per template."""

    FAMILIES = {
        'includes/sidebar_products.html': (
            'products.html',
            'product_detail.html',
            'product_overview.html',
        ),
        'includes/sidebar_projects.html': (
            'projects.html',
            'project_detail.html',
        ),
    }

    def _src(self, name):
        return Path(TEMPLATES_DIR, name).read_text(encoding='utf-8')

    def test_each_page_renders_the_shared_include(self):
        for include, pages in self.FAMILIES.items():
            self.assertTrue(
                Path(TEMPLATES_DIR, include).is_file(),
                f'{include} 不存在')
            for page in pages:
                self.assertIn(
                    '{% include "' + include + '"', self._src(page),
                    f'{page} 没有引用共用侧栏 {include}')

    def test_no_page_keeps_its_own_copy_of_the_tree(self):
        for page in (p for pages in self.FAMILIES.values() for p in pages):
            src = self._src(page)
            self.assertNotIn(
                '<aside class="sidebar-nav"', src,
                f'{page} 仍内联着侧栏树，会和 include 产生第二份副本')
            self.assertNotIn('sidebar-nav-grandchild', src,
                             f'{page} 仍内联着侧栏的三级链接')

    def test_include_keeps_the_toggle_dom_contract(self):
        """input/label/aside must stay siblings in that order (~ selector)."""
        for include in self.FAMILIES:
            self.assertRegex(
                self._src(include),
                r'<input type="checkbox" id="sidebarToggle"[^>]*>'
                r'\s*<label for="sidebarToggle"[^>]*>[^<]*</label>'
                r'\s*<aside class="sidebar-nav"',
                f'{include}: 侧栏抽屉的 checkbox-hack 结构被破坏')

    def test_both_variants_are_expressed_in_the_include(self):
        # 列表页 / 详情页的两套外观必须在 include 内用条件区分，
        # 而不是靠各页面再包一层覆盖。
        product = self._src('includes/sidebar_products.html')
        self.assertIn('{% if sidebar_dense %}', product)
        self.assertIn('class="sidebar-nav-all', product)
        project = self._src('includes/sidebar_projects.html')
        self.assertIn('{% trans "Project Categories" %}', project)
        self.assertIn('{% trans "Filter by Application" %}', project)

    def test_every_sidebar_page_renders_one_tree(self):
        for url in ('/products/', '/projects/', '/products/fl6m/',
                    '/products/m-series/',
                    '/projects/yuanshen-sports-centre-stadium/'):
            with self.subTest(url=url):
                html = self.client.get(
                    url, HTTP_HOST='localhost').content.decode()
                self.assertEqual(
                    html.count('<aside class="sidebar-nav">'), 1,
                    f'{url}: 侧栏应恰好渲染一次')
                self.assertEqual(
                    html.count('id="sidebarToggle"'), 1,
                    f'{url}: 抽屉 checkbox 应恰好一次')


class ProductCardWholeLinkTests(TestCase):
    """`/products/` cards must be clickable everywhere, not just on the image."""

    def _listing(self):
        resp = self.client.get('/products/', HTTP_HOST='localhost')
        self.assertEqual(resp.status_code, 200)
        return resp.content.decode()

    def test_card_element_is_the_link(self):
        html = self._listing()
        self.assertRegex(
            html,
            r'<a href="[^"]+"\s+class="product-card reveal"[^>]*>',
            '产品卡本身必须是 <a>，否则标题/描述/规格不可点')
        self.assertNotIn('<div class="product-card reveal">', html,
                         '产品卡仍是 <div>，只有图片可点')

    def test_card_contains_exactly_one_link(self):
        html = self._listing()
        start = html.find('class="product-card reveal"')
        self.assertGreater(start, 0, '没有渲染出产品卡')
        card_start = html.rfind('<a ', 0, start)
        card_end = html.find('</a>', start)
        self.assertGreater(card_end, card_start, '产品卡没有闭合的 </a>')
        card = html[card_start:card_end]
        self.assertEqual(
            card.count('<a '), 1,
            '卡片内部还有第二个 <a>：嵌套链接非法，外层的点击也会吞掉内层')

    def test_title_description_and_specs_are_inside_the_card_link(self):
        html = self._listing()
        start = html.find('class="product-card reveal"')
        card_start = html.rfind('<a ', 0, start)
        card = html[card_start:html.find('</a>', start)]
        for marker in ('product-card-title', 'product-card-desc',
                       'product-card-specs'):
            self.assertIn(marker, card,
                          f'{marker} 不在整卡链接范围内，仍然点不到')
