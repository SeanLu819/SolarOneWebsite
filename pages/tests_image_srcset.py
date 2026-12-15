"""响应式图片 srcset 守卫 —— 批次 C (v1.10.18)

背景（实测结论，2026-10-06）
---------------------------
`static/images/` 下 262 张源图里绝大多数是 1920px 宽，而列表卡在桌面端
的实际渲染宽度只有 ~342px（实测：`(1280-64-26*2)/3 - 2 - 22*2 = 342.00px`）。
单 `src` 意味着**每张卡片都在下载 1920px 原图**再让浏览器缩小 —— 4~10 倍
的无效字节，且 2x/3x retina 上反而模糊。

批次 C 的修法：为每张源图生成 360/720/1248 三档变体，模板输出
`<img srcset sizes>`，让浏览器按 DPR × CSS 槽宽自选。

本守卫锁死的不变量
----------------
1. **变体不能落在源图旁边。** 🔴 真实踩过的坑：`_variant_abs()` 早期用
   `src_abs.replace('static/images/', ...)` 拼路径，Windows 下
   `os.path.join` 产出反斜杠 ⇒ replace 静默 no-op ⇒ 786 个 `@<w>w.webp`
   被写进 `static/images/<cat>/<slug>/`。而
   `pages/views/utils.py` 的画廊/封面枚举是 `os.listdir` per-slug 目录的
   ⇒ 变体会被当成真实图集图片被列表化和可能选为封面。
   现在 `_variant_abs()` 按路径组件切分（分隔符无关），并在
   `ensure_variants()` 入口加了硬闸：变体路径不含 `_variants` 组件就
   **抛 ValueError**，绝不静默产出 0 个。
2. **模板真的接上了 filter。** 只断言"模板里有 srcset 字样"会被
   `{% load %}` 缺失 / filter 名拼错 / 属性在注释里骗过去；这里断言
   **渲染后的 HTML**。
3. **变体文件真的在磁盘上。** 断言由 `_load_seed()` / 实际目录派生，
   不写死数量（铁律 7）。
4. **URL 反推 + 哈希剥离。** 生产 `image_url` 可能带
   ManifestStaticFilesStorage 哈希段；变体 URL 必须走 Django `static()`
   才能同时适配 dev(无哈希)/prod(有哈希)。
"""
import os
import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase, override_settings
from django.templatetags.static import static
from django.urls import reverse
from django.utils import translation

from pages.image_variants import (
    CATEGORIES,
    SRCSET_WIDTHS,
    _VARIANT_ROOT,
    _variant_abs,
    build_src,
    build_srcset,
    canonical_rel_from_url,
    ensure_variants,
    strip_hash_suffix,
    variant_rel,
)

_IMAGES_DIR = os.path.join(str(settings.BASE_DIR), 'static', 'images')
_VARIANTS_DIR = os.path.join(_IMAGES_DIR, _VARIANT_ROOT)

# 卡片内容框实测宽度见模块 docstring；sizes 里用 vw 表达同一意图
# 🔴 Hard-coded on purpose. An earlier version imported CATEGORIES / asserted
# against SRCSET_WIDTHS from the implementation, which made both checks
# tautologies: mutating either constant moved the expectation with it and the
# guards stayed green (mutation probes P4 and P6 proved it). Widths and coverage
# are product decisions (360 = card 1x, 720 = card 2x, 1248 = max render
# width), so the test states them independently of the code.
_EXPECTED_CATEGORIES = ('products', 'projects', 'news', 'products_page')
_EXPECTED_WIDTHS = (360, 720, 1248)
_CATEGORIES = _EXPECTED_CATEGORIES


def _markup(text):
    """剥掉 HTML / Django / CSS 注释，避免断言被自己写的注释反噬（铁律 13）。"""
    text = re.sub(r'<!--.*?-->', '', text, flags=re.S)
    text = re.sub(r'\{#.*?#\}', '', text, flags=re.S)
    text = re.sub(r'\{% comment %\}.*?\{% endcomment %\}', '', text, flags=re.S)
    text = re.sub(r'/\*.*?\*/', '', text, flags=re.S)
    return text


def _tag_imgs(html):
    """返回渲染 HTML 里所有 <img ...> 开标签。"""
    return re.findall(r'<img\b[^>]*>', _markup(html), flags=re.I)


def _has_srcset(img_tag):
    return re.search(r'\bsrcset\s*=\s*"([^"]*)"', img_tag, flags=re.I) is not None


def _srcset_widths(img_tag):
    """Parse ONLY the width descriptors out of a srcset attribute.

    A srcset is a comma-separated candidate list where each candidate is
    ``<url> <descriptor>``. The URL itself ends in the ``~<w>w`` marker, so a
    naive ``(\\d+)w`` regex over the whole attribute double-counts (once from
    the URL, once from the descriptor). Split candidates and read the trailing
    token instead. The ``(?<![\\d%])`` guard additionally rejects percent-encoded
    markers (``%40360w`` used to parse as a bogus 40360w descriptor).
    """
    m = re.search(r'\bsrcset\s*=\s*"([^"]*)"', img_tag, flags=re.I)
    if not m:
        return []
    widths = []
    for candidate in m.group(1).split(','):
        tokens = candidate.split()
        if len(tokens) < 2:
            continue
        dm = re.fullmatch(r'(?<![\d%])(\d+)w', tokens[-1])
        if dm:
            widths.append(int(dm.group(1)))
    return sorted(widths)


class VariantLayoutTests(SimpleTestCase):
    """纯函数层：路径推导 / 哈希剥离 / 变体目录隔离。"""

    def test_variant_path_never_lands_next_to_source(self):
        """🔴 分隔符回归：Windows 反斜杠不得让镜像拼装退化。

        这是 786 文件污染事故的根因。逐个平台形态都断言变体目录里
        一定含 `_variants`，且**不等于**源目录。
        """
        for src in (
            os.path.join('E:\\proj', 'static', 'images', 'products', 'rt410', 'a.webp'),
            'static/images/projects/foo/bar.webp',
            '/abs/posix/static/images/news/slug/cover.png',
        ):
            with self.subTest(src=src):
                v = _variant_abs(src, 360)
                self.assertIn(_VARIANT_ROOT, v.split(os.sep),
                              'variant escaped the _variants tree: %r -> %r' % (src, v))
                self.assertNotEqual(os.path.dirname(v), os.path.dirname(src))
                self.assertIn('~360w', v)

    def test_ensure_variants_raises_when_layout_escapes(self):
        """闸必须**大声失败**，不能静默返回 []（静默 = 假绿）。"""
        import tempfile

        from PIL import Image

        d = tempfile.mkdtemp()
        src = os.path.join(d, 'x.webp')  # 路径里没有 images 组件
        Image.new('RGB', (1920, 1080), (10, 20, 30)).save(src, 'WEBP')
        with self.assertRaises(ValueError):
            ensure_variants(src)

    def test_hash_suffix_is_stripped_once(self):
        self.assertEqual(strip_hash_suffix('rt410-a.abc123de.webp'), 'rt410-a.webp')
        # 幂等：已无哈希的名字不能被再剥一刀
        self.assertEqual(strip_hash_suffix('rt410-a.webp'), 'rt410-a.webp')
        # 目录名里的点不该被当成哈希
        self.assertEqual(
            strip_hash_suffix('my.project.webp'), 'my.project.webp')

    def test_canonical_rel_reverses_static_url(self):
        self.assertEqual(
            canonical_rel_from_url(
                '/static/images/products/rt410/rt410-a.abc123de.webp'),
            'images/products/rt410/rt410-a.webp')
        # 非 static / 空 URL → 空串（模板据此省略属性）
        self.assertEqual(canonical_rel_from_url(''), '')
        self.assertEqual(canonical_rel_from_url(None), '')

    def test_media_and_cdn_urls_get_no_variant(self):
        """🔴 v1.10.23 — only ``static/images/`` has variant siblings.

        The variant generator writes exclusively under
        ``static/images/_variants/``. A media upload or a CDN URL therefore has
        no ``~360w`` file anywhere, and the earlier version passed its path
        straight through — ``static()`` then produced
        ``/static/media/products_page/VSP9M-01~360w.webp``, a 404. The browser
        picks a candidate from ``srcset`` rather than the ``src`` beside it, so
        the image was visibly broken on ``/products/`` and on the stadium page
        (whose VSP card resolves through the media fallback locally).

        Returning '' makes ``build_srcset`` emit nothing, the template omits the
        attribute, and the browser falls back to the working ``src``.
        """
        for url in ('/media/products_page/vsp9m-01.webp',
                    'media/products_page/vsp9m-01.webp',
                    'https://cdn.example.com/a.webp',
                    '//cdn.example.com/a.webp'):
            with self.subTest(url=url):
                self.assertEqual(
                    canonical_rel_from_url(url), '',
                    '%s has no local variant and must not be resolved to one'
                    % url)
                self.assertEqual(
                    build_srcset(url), '',
                    '%s produced a srcset pointing at files that do not exist'
                    % url)

    def test_a_relative_static_path_still_resolves(self):
        """The fix must not swallow the seed-shaped relative form."""
        self.assertEqual(
            canonical_rel_from_url('images/products/rt410/rt410-a.webp'),
            'images/products/rt410/rt410-a.webp')
        self.assertNotEqual(
            build_srcset('images/products/rt410/rt410-a.webp'), '')

    def test_implementation_covers_every_declared_category(self):
        """Implementation must cover exactly the categories we promise to cover.

        Without this, dropping a category is invisible: the on-disk tests would
        scan the same reduced set the generator walks (tautology).
        """
        for cat in _EXPECTED_CATEGORIES:
            self.assertIn(
                cat, CATEGORIES,
                'category %r is expected to get responsive variants but is not '
                'in pages.image_variants.CATEGORIES' % cat)
        self.assertTrue(
            set(CATEGORIES) >= set(_EXPECTED_CATEGORIES),
            'CATEGORIES lost coverage: %s' % (set(_EXPECTED_CATEGORIES) - set(CATEGORIES),))

    def test_implementation_ships_the_declared_widths(self):
        """The shipped width ladder must match the declared one, exactly.

        Guards the srcset contract: dropping 1248 would silently cap every
        hero/lightbox at 720 (probe P6 showed an SRCSET_WIDTHS-derived
        assertion could not see this).
        """
        self.assertEqual(
            tuple(SRCSET_WIDTHS), _EXPECTED_WIDTHS,
            'SRCSET_WIDTHS drifted from the declared responsive ladder')

    def test_no_upscale_for_small_source(self):
        """🔴 A 200px-wide source must NOT be blown up to 1248px.

        Asserted by *running* the generator on a synthetic small image, not by
        inspecting the pre-generated files — mutating the `min(w, src_w)` clamp
        left those files untouched and the guard stayed green (probe P5).
        """
        import tempfile

        from PIL import Image

        d = tempfile.mkdtemp()
        # the path must contain an `images` component for the mirror to work
        img_dir = os.path.join(d, 'images', 'products', 'tiny')
        os.makedirs(img_dir)
        src = os.path.join(img_dir, 'tiny.webp')
        Image.new('RGB', (200, 150), (12, 34, 56)).save(src, 'WEBP')

        created = ensure_variants(src, widths=(360, 720, 1248))
        self.assertTrue(created, 'generator produced no variants for a small source')
        for path in created:
            with Image.open(path) as im:
                vw = im.size[0]
            self.assertEqual(
                vw, 200,
                'small source was UPSCALED to %dpx (must clamp to source width)' % vw)
            self.assertLessEqual(vw, 200)

    def test_variant_rel_mirrors_into_variants_root(self):
        self.assertEqual(
            variant_rel('images/products/x/n.webp', 720),
            'images/_variants/products/x/n~720w.webp')

    def test_build_srcset_uses_static_and_all_widths(self):
        """变体 URL 必须走 `static()`：dev 无哈希、prod 有哈希，统一入口。"""
        url = '/static/images/products/rt410/rt410-a.abc123de.webp'
        out = build_srcset(url)
        self.assertTrue(out)
        for w in _EXPECTED_WIDTHS:
            self.assertIn('%dw' % w, out)
        # 走 static() => 以 STATIC_URL 开头
        self.assertIn(static('images/_variants/products/rt410/rt410-a~720w.webp'), out)

    def test_build_srcset_empty_url_returns_empty(self):
        self.assertEqual(build_srcset(''), '')
        self.assertEqual(build_src(None), '')

    def test_build_src_default_width(self):
        url = '/static/images/products/rt410/rt410-a.webp'
        self.assertIn('~720w', build_src(url))
        self.assertIn('~1248w', build_src(url, 1248))

    # ---- 孤儿变体清理（2026-12-14，--prune-orphans）-----------------------
    @staticmethod
    def _orphan_fixture():
        """建一个「一张活图 + 一个活变体 + 一个死变体」的最小目录树。"""
        import tempfile

        from PIL import Image

        tmp = tempfile.mkdtemp()
        images_dir = os.path.join(tmp, 'images')
        live_dir = os.path.join(images_dir, 'products', 'x')
        var_dir = os.path.join(images_dir, _VARIANT_ROOT, 'products', 'x')
        os.makedirs(live_dir)
        os.makedirs(var_dir)
        Image.new('RGB', (400, 300), (1, 2, 3)).save(
            os.path.join(live_dir, 'live.webp'), 'WEBP')
        live_variant = os.path.join(var_dir, 'live~360w.webp')
        dead_variant = os.path.join(var_dir, 'dead~360w.webp')
        for path in (live_variant, dead_variant):
            Image.new('RGB', (100, 75), (4, 5, 6)).save(path, 'WEBP')
        return images_dir, live_variant, dead_variant

    def test_prune_orphan_variants_removes_only_dead_variants(self):
        from pages.image_variants import prune_orphan_variants

        images_dir, live_variant, dead_variant = self._orphan_fixture()
        result = prune_orphan_variants(images_dir)
        self.assertEqual(result['removed'], 1, '只应删掉没有源图的那一个变体')
        self.assertGreater(result['bytes'], 0)
        self.assertTrue(os.path.isfile(live_variant), '源图还在，变体被误删了')
        self.assertFalse(os.path.exists(dead_variant), '孤儿变体没有被清理')

    def test_generate_all_is_additive_by_default(self):
        """默认不删：本地批量跑一次生成不能悄悄销毁磁盘上已有的变体。"""
        from pages.image_variants import generate_all

        images_dir, _live, dead_variant = self._orphan_fixture()
        summary = generate_all(base_dir=images_dir, categories=('products',),
                               widths=(360,), quality=80)
        self.assertEqual(summary['variants_pruned'], 0)
        self.assertTrue(os.path.isfile(dead_variant),
                        '未加 --prune-orphans 时不得删除任何文件')
        self.assertEqual(summary['errors'], 0)

    def test_generate_all_reports_errors_when_variants_are_missing(self):
        """生成失败必须计入 errors（build.sh 据此非零退出，不能假绿）。"""
        from unittest import mock

        from pages.image_variants import generate_all

        images_dir, _live, _dead = self._orphan_fixture()
        with mock.patch('pages.image_variants.ensure_variants', return_value=[]):
            # 360w 的活变体已存在；用 720w 确保「一档都不存在」，模拟 Pillow 缺失。
            summary = generate_all(base_dir=images_dir, categories=('products',),
                                   widths=(720,))
        self.assertEqual(summary['errors'], 1,
                         '缺档位必须计入 errors，否则构建会把 404 的 srcset 发上线')


class VariantOnDiskTests(SimpleTestCase):
    """磁盘层：变体确实存在于隔离目录，且源目录没被污染。"""

    def test_no_variant_file_next_to_source(self):
        """🔴 污染守卫：per-slug 源目录里不允许出现 `@<w>w` 文件。"""
        bad = []
        for cat in _CATEGORIES:
            cat_dir = os.path.join(_IMAGES_DIR, cat)
            if not os.path.isdir(cat_dir):
                continue
            for dirpath, dirnames, filenames in os.walk(cat_dir):
                dirnames[:] = [d for d in dirnames
                               if d not in (_VARIANT_ROOT, '_source', 'processed')]
                for fn in filenames:
                    if re.search(r'[@~]\d+w\.(webp|png|jpg|jpeg)$', fn, re.I):
                        bad.append(os.path.join(dirpath, fn))
        self.assertEqual(
            bad, [],
            'variants leaked into source dirs (breaks gallery/cover enumeration): '
            '%s' % bad[:5])

    def test_variants_exist_for_every_source(self):
        """每个源图的每一档变体都必须在磁盘上（数量从目录派生，不写死）。"""
        if not os.path.isdir(_VARIANTS_DIR):
            self.skipTest('variants not generated yet — run scripts/gen_image_variants.py')
        missing = []
        expected = 0
        for cat in _CATEGORIES:
            cat_dir = os.path.join(_IMAGES_DIR, cat)
            if not os.path.isdir(cat_dir):
                continue
            for dirpath, dirnames, filenames in os.walk(cat_dir):
                dirnames[:] = [d for d in dirnames
                               if d not in (_VARIANT_ROOT, '_source', 'processed')]
                for fn in filenames:
                    if not fn.lower().endswith(
                            ('.webp', '.jpg', '.jpeg', '.png', '.gif')):
                        continue
                    for w in _EXPECTED_WIDTHS:
                        expected += 1
                        v = _variant_abs(os.path.join(dirpath, fn), w)
                        if not os.path.isfile(v):
                            missing.append(v)
        self.assertTrue(expected > 0, 'no source images found — guard would be vacuous')
        self.assertEqual(
            missing, [],
            '%d variant(s) missing (run scripts/gen_image_variants.py): %s'
            % (len(missing), missing[:5]))

    def test_variants_are_never_upscaled(self):
        """变体宽度 = min(档位, 源宽) —— 小图不许被放大糊掉。"""
        if not os.path.isdir(_VARIANTS_DIR):
            self.skipTest('variants not generated yet')
        from PIL import Image

        for cat in _CATEGORIES:
            cat_dir = os.path.join(_IMAGES_DIR, cat)
            if not os.path.isdir(cat_dir):
                continue
            for dirpath, dirnames, filenames in os.walk(cat_dir):
                dirnames[:] = [d for d in dirnames
                               if d not in (_VARIANT_ROOT, '_source', 'processed')]
                for fn in filenames:
                    if not fn.lower().endswith(('.webp', '.jpg', '.jpeg', '.png')):
                        continue
                    src = os.path.join(dirpath, fn)
                    with Image.open(src) as im:
                        src_w = im.size[0]
                    for w in _EXPECTED_WIDTHS:
                        v = _variant_abs(src, w)
                        if not os.path.isfile(v):
                            continue
                        with Image.open(v) as vim:
                            vw = vim.size[0]
                        self.assertEqual(
                            vw, min(w, src_w),
                            '%s: variant width drifted from min(%d, %d)'
                            % (v, w, src_w))
                        self.assertLessEqual(
                            vw, src_w, '%s was UPSCALED beyond its source' % v)


class RenderedSrcsetTests(SimpleTestCase):
    """🔴 渲染层：断言渲染出的 HTML 真的带 srcset/sizes（铁律 22）。

    只查模板源码会被 `{% load %}` 缺失 / filter 拼错骗过去；必须打真页面。

    🔴 铁律 19：测试库是**空的**，且本地 `IS_VERCEL=False` ⇒ 新闻列表走
    `_get_news_from_db()` ⇒ `articles=[]` ⇒ 模板**正确地**渲染零张卡片。
    那样这条断言会恒绿（假守卫）。所以整组跑在 `IS_VERCEL=True` 下 ——
    这既是**生产真实路径**（生产零 DB 走 seed），也让列表页有内容可断言。
    """

    LIST_URLS = (
        ('en', '/products/'),
        ('en', '/projects/'),
        ('en', '/news/'),
    )

    def _get(self, path, lang='en'):
        with translation.override(lang):
            with override_settings(IS_VERCEL=True):
                return self.client.get(path, HTTP_HOST='localhost').content.decode('utf-8')

    def test_list_pages_cards_carry_srcset(self):
        for lang, path in self.LIST_URLS:
            with self.subTest(path=path):
                html = _markup(self._get(path, lang))
                imgs = _tag_imgs(html)
                self.assertTrue(imgs, 'no <img> rendered on %s' % path)
                # Non-vacuity: the page must actually have rendered repeated
                # card images, otherwise a filter regression could hide behind
                # an empty list (iron rule 19).
                self.assertGreaterEqual(
                    len(imgs), 3,
                    '%s rendered only %d img(s) — likely an empty list, so the '
                    'srcset assertion below would be vacuous' % (path, len(imgs)))
                responsive = [t for t in imgs if _has_srcset(t)]
                self.assertTrue(
                    responsive,
                    '%s rendered %d img(s) but none carried srcset — batch C '
                    'filter is not wired' % (path, len(imgs)))
                for tag in responsive:
                    self.assertEqual(
                        _srcset_widths(tag), sorted(_EXPECTED_WIDTHS),
                        'srcset width descriptors incomplete on %s: %s' % (path, tag[:120]))
                    self.assertIn('sizes=', tag, 'srcset without sizes defeats DPR picking')

    def test_responsive_srcset_urls_are_static_urls(self):
        """srcset 里的 URL 必须以 STATIC_URL 开头（不是裸相对路径）。"""
        html = _markup(self._get('/products/'))
        found = 0
        for tag in _tag_imgs(html):
            m = re.search(r'\bsrcset\s*=\s*"([^"]*)"', tag, flags=re.I)
            if not m:
                continue
            for candidate in m.group(1).split(','):
                url = candidate.strip().split(' ')[0]
                if not url:
                    continue
                found += 1
                self.assertTrue(
                    url.startswith(settings.STATIC_URL),
                    'srcset candidate not a static URL: %r' % url)
                self.assertIn(
                    _VARIANT_ROOT, url,
                    'srcset candidate not pointing at the _variants tree: %r' % url)
                # 🔴 regression: the width marker was '@', which static()
                # percent-encoded to %40, yielding '%40360w'. The browser then
                # sees a 40360w descriptor. The marker must stay literal.
                self.assertNotIn(
                    '%40', url,
                    'width marker got percent-encoded (marker must be URL-safe): %r' % url)
                self.assertNotIn(
                    '%', url,
                    'srcset candidate contains percent-encoding: %r' % url)
                self.assertRegex(
                    url, r'~\d+w\.[a-z]+$',
                    'variant URL must end in the literal ~<width>w marker: %r' % url)
        self.assertTrue(found, 'no srcset candidates found on /products/')

    def test_lazy_loading_preserved_on_cards(self):
        """批次 C 不得回退既有 lazy：首屏下卡片仍需 lazy。"""
        html = _markup(self._get('/products/'))
        tags = [t for t in _tag_imgs(html) if _has_srcset(t)]
        self.assertTrue(tags)
        self.assertTrue(
            all('loading="lazy"' in t for t in tags),
            'a responsive product card lost loading="lazy"')

    def test_detail_pages_carry_srcset(self):
        for path in ('/projects/football-field-led-retrofit/',):
            with self.subTest(path=path):
                url = reverse('project_detail', kwargs={'slug': 'football-field-led-retrofit'})
                html = _markup(self._get(url))
                imgs = _tag_imgs(html)
                self.assertTrue(imgs, 'no <img> rendered on %s' % url)
                self.assertTrue(
                    any(_has_srcset(t) for t in imgs),
                    '%s has no responsive image at all' % url)


# ---------------------------------------------------------------------------
# 图片固有尺寸（width/height）守卫 —— 2026-12-14
#
# 问题：图片只有在字节到达后才有尺寸，浏览器先按 0 高排版，落地时整段内容
# 下移（CLS）。`/products/fl6m/` 15 张、`/projects/` 13 张、
# `/stadium-lighting/` 14 张 `<img>` 当时都没有 width/height。
#
# 修法：构建期把源图固有尺寸写进 `pages/static_index_data.IMAGE_SIZES`，
# 模板用 `{% img_wh %}` 输出 `width="…" height="…"`。这里锁死：
#   ① 数值必须等于 Pillow 读到的真实尺寸（绝不编造比例 → 否则图片被拉伸）
#   ② media / CDN URL 必须返回空（没有本地源图可查）
#   ③ 三个目标页面的静态图必须全部带上这对属性（渲染层断言，不是查模板源码）
# ---------------------------------------------------------------------------
class IntrinsicImageSizeTests(SimpleTestCase):
    """`{% img_wh %}` / `intrinsic_size()` 的尺寸契约。"""

    TARGET_PAGES = ('/products/fl6m/', '/projects/', '/stadium-lighting/')

    def _get(self, path):
        with translation.override('en'):
            with override_settings(IS_VERCEL=True):
                return self.client.get(path, HTTP_HOST='localhost').content.decode('utf-8')

    # ---- ① 尺寸真实性 -----------------------------------------------------
    def test_intrinsic_size_matches_pillow_on_a_committed_source(self):
        """磁盘回退路径必须给出真实像素尺寸（不是猜的 16:9）。"""
        from PIL import Image

        from pages.image_variants import intrinsic_size

        sources = sorted(
            p for p in Path(_IMAGES_DIR, 'products').rglob('*.webp')
            if _VARIANT_ROOT not in p.parts)
        self.assertTrue(sources, 'products/ 下没有 webp 源图 —— 守卫会空跑')
        sample = sources[0]
        url = '/static/images/products/' + \
            sample.relative_to(Path(_IMAGES_DIR, 'products')).as_posix()
        with Image.open(sample) as im:
            expected = tuple(im.size)
        self.assertEqual(intrinsic_size(url), expected)
        # 生产 URL 带内容哈希，必须剥掉后才能命中同一条记录。
        hashed = url.replace('.webp', '.0123456789ab.webp')
        self.assertEqual(intrinsic_size(hashed), expected)

    def test_media_and_cdn_urls_have_no_intrinsic_size(self):
        """没有本地源图的 URL 返回 None —— 宁缺属性，不许编一个比例。"""
        from pages.image_variants import intrinsic_size

        for url in ('/media/products_page/vsp9m-01.webp',
                    'https://cdn.example.com/a.webp',
                    '', None):
            with self.subTest(url=url):
                self.assertIsNone(intrinsic_size(url))

    def test_build_image_sizes_skips_variants_and_strips_hashes(self):
        """索引只收源图：`_variants/` 不进表，哈希名归一化成规范路径。"""
        import tempfile

        from PIL import Image

        from pages.static_index import build_image_sizes

        tmp = tempfile.mkdtemp()
        os.makedirs(os.path.join(tmp, 'images', 'products', 'x'))
        os.makedirs(os.path.join(tmp, 'images', '_variants', 'products', 'x'))
        Image.new('RGB', (640, 480)).save(
            os.path.join(tmp, 'images', 'products', 'x', 'a.0123456789ab.webp'), 'WEBP')
        Image.new('RGB', (360, 270)).save(
            os.path.join(tmp, 'images', '_variants', 'products', 'x', 'a~360w.webp'),
            'WEBP')

        sizes = build_image_sizes(tmp)
        self.assertEqual(sizes, {'images/products/x/a.webp': (640, 480)})

    # ---- ② 渲染层：三个目标页面 ------------------------------------------
    def test_target_pages_render_width_and_height_on_every_image(self):
        for path in self.TARGET_PAGES:
            with self.subTest(path=path):
                imgs = _tag_imgs(self._get(path))
                static_imgs = [t for t in imgs if '/static/' in t or 'src="images/' in t]
                self.assertGreaterEqual(
                    len(static_imgs), 3,
                    '%s rendered only %d static image(s) — likely an empty list, '
                    'so this guard would be vacuous' % (path, len(static_imgs)))
                missing = [
                    t[:120] for t in static_imgs
                    if not re.search(r'\bwidth="\d+"', t)
                    or not re.search(r'\bheight="\d+"', t)
                ]
                self.assertEqual(
                    missing, [],
                    '%s: %d image(s) without width/height (CLS risk): %s'
                    % (path, len(missing), missing[:3]))


# ---------------------------------------------------------------------------
# 2026-12-15 追加：首页 / 新闻列表 / 联系页的静态图宽高
#
# 上一批（上面的 IntrinsicImageSizeTests）只覆盖 /products/fl6m/、/projects/、
# /stadium-lighting/。线上验收发现三处仍是裸 <img>：首页的 hero-main-1、
# home-products、home-project，/news/ 的卡片封面，/contact/ 的四个代理商头像。
#
# 这里锁的两件事：
#   ① width/height 必须等于源图的真实像素 —— 不是猜的 16:9，也不是从实现里
#      抄出来的常量。首页/联系页把尺寸写死（物理事实），新闻封面直接 Pillow
#      读文件，所以换图后比例变了测试会红。
#   ② 首页 hero 是 LCP 元素：属性只做固有比例提示，几何尺寸仍由 CSS 钉死
#      （.hero-slide 是 absolute + inset:0 + 100%/100%），否则加属性会改布局。
# ---------------------------------------------------------------------------
class RemainingStaticImageDimensionTests(SimpleTestCase):
    """首页 / 联系页 / 新闻列表：静态图必须带真实固有宽高。"""

    #: (页面, 规范静态路径, 源图真实像素) —— 像素是物理事实，独立于实现写死。
    CASES = (
        ('/', 'images/hero-main-1.webp', (1920, 1080)),
        ('/', 'images/home-products.webp', (1200, 640)),
        ('/', 'images/home-project.webp', (1200, 640)),
        ('/contact/', 'images/agent-usa.webp', (300, 302)),
        ('/contact/', 'images/agent-germany.webp', (300, 110)),
        ('/contact/', 'images/agent-france.webp', (193, 65)),
        ('/contact/', 'images/agent-chile.webp', (300, 102)),
    )

    def _get(self, path):
        with translation.override('en'):
            with override_settings(IS_VERCEL=True):
                resp = self.client.get(path, HTTP_HOST='localhost')
        self.assertEqual(resp.status_code, 200, path)
        return resp.content.decode('utf-8')

    @staticmethod
    def _img_for(html, rel):
        for tag in _tag_imgs(html):
            m = re.search(r'\bsrc="([^"]+)"', tag)
            if m and canonical_rel_from_url(m.group(1)) == rel:
                return tag
        return None

    def test_home_and_contact_images_carry_their_real_intrinsic_size(self):
        pages = []
        for path, _rel, _size in self.CASES:
            if path not in pages:
                pages.append(path)
        for path in pages:
            html = self._get(path)
            for case_path, rel, (width, height) in self.CASES:
                if case_path != path:
                    continue
                with self.subTest(path=path, image=rel):
                    tag = self._img_for(html, rel)
                    self.assertIsNotNone(
                        tag, '%s: 找不到 src 解析为 %s 的 <img>（守卫会空跑）'
                        % (path, rel))
                    self.assertIn(
                        'width="%d"' % width, tag,
                        '%s: %s 的 width 应等于源图真实宽度 %d'
                        % (path, rel, width))
                    self.assertIn(
                        'height="%d"' % height, tag,
                        '%s: %s 的 height 应等于源图真实高度 %d'
                        % (path, rel, height))

    def test_news_card_covers_are_sized_from_their_source(self):
        """新闻卡片封面：静态图必须带真实宽高；media 图不许编一个比例。"""
        from PIL import Image

        html = self._get('/news/')
        blocks = re.findall(
            r'<div class="news-card-cover">(.*?)</div>', _markup(html), re.S)
        self.assertTrue(blocks, '/news/ 没有渲染出任何卡片封面 —— 守卫会空跑')
        checked = 0
        for block in blocks:
            for tag in _tag_imgs(block):
                m = re.search(r'\bsrc="([^"]+)"', tag)
                self.assertIsNotNone(m, 'news 卡片封面 <img> 没有 src')
                rel = canonical_rel_from_url(m.group(1))
                if not rel:
                    # media / CDN 封面没有本地源图可查：宁缺属性，不编比例。
                    self.assertNotIn('width="', tag, 'media 封面不得凭空生成 width')
                    self.assertNotIn('height="', tag, 'media 封面不得凭空生成 height')
                    continue
                src_path = Path(str(settings.BASE_DIR), 'static', *rel.split('/'))
                self.assertTrue(src_path.is_file(), '源图不存在: %s' % src_path)
                with Image.open(src_path) as im:
                    width, height = im.size
                self.assertIn('width="%d"' % width, tag,
                              'news 封面 %s 缺真实 width' % rel)
                self.assertIn('height="%d"' % height, tag,
                              'news 封面 %s 缺真实 height' % rel)
                checked += 1
        self.assertGreaterEqual(checked, 1, '没有一张静态封面被检查到 —— 守卫会空跑')

    def test_hero_slide_geometry_is_still_owned_by_css(self):
        """hero 的 width/height 只是比例提示：CSS 必须继续钉死盒子尺寸。"""
        css = Path(settings.BASE_DIR, 'static', 'css', 'base.css').read_text(
            encoding='utf-8')
        start = css.index('.hero-slide {')
        block = css[start:css.index('}', start)]
        for decl in ('position: absolute', 'inset: 0', 'width: 100%', 'height: 100%'):
            self.assertIn(
                decl, block,
                'hero 的 width/height 属性只有在 CSS 掌舵几何尺寸时才安全，'
                '缺 %r 会让 LCP 元素布局随属性变化（2026-12-15）' % decl)


# ---------------------------------------------------------------------------
# 2026-12-15 收尾：全站英文页的固有宽高覆盖
#
# 上面两条守卫只点名了少数页面。线上验收扫了 62 个英文页，597 张真实
# `<img>` 里仍有 295 张（32 页）没有 width/height：22 个项目详情的画廊、
# /products/ 的横幅与产品卡、三个 series 概览页、/about/ 的 3 个图标、
# 新闻详情里的封面/相关卡/正文插图。
#
# 这里不再按页面点名，而是**全量渲染**并锁两件事：
#   ① 每张静态图都必须带 width/height（缺失即失败，逐条列出）。
#   ② 数值必须等于源图的真实像素（Pillow 读盘）。这条防的是"随便写个
#      16:9"式修复 —— 属性一旦与真实比例不符，图片会被拉伸。
# 取不到源图的 URL（/media/ 上传、CDN）按既有契约不输出属性，这里跳过；
# 但会断言它们没有凭空生成 width/height。
# ---------------------------------------------------------------------------
class SitewideImageDimensionCoverageTests(SimpleTestCase):
    """62 个英文公开页：真实 <img> 的 width/height 必须齐全且真实。"""

    #: 不依赖内容行的集合页（产品/项目/新闻详情由 seed 派生）。
    COLLECTION_PATHS = (
        '/', '/products/', '/stadium-lighting/', '/projects/', '/projects/football/',
        '/projects/tennis/', '/about/', '/privacy/', '/terms/', '/contact/', '/news/',
    )

    #: 真实 <img> 总数按页面渲染结果计（当前 597 张静态图）。
    #: 下限故意留足余量：内容增删不该让守卫空跑。
    MIN_STATIC_IMAGES = 500
    MIN_PAGES = 50

    @staticmethod
    def _urls():
        from pages.seed_data import SEED_DATA

        urls = list(SitewideImageDimensionCoverageTests.COLLECTION_PATHS)
        urls += ['/products/%s/' % p['slug'] for p in SEED_DATA['products']]
        urls += ['/projects/%s/' % p['slug'] for p in SEED_DATA['projects']]
        urls += ['/news/%s/' % n['slug'] for n in SEED_DATA['news']]
        return urls

    def _get(self, path):
        with translation.override('en'):
            with override_settings(IS_VERCEL=True):
                resp = self.client.get(path, HTTP_HOST='localhost')
        self.assertEqual(resp.status_code, 200, path)
        return resp.content.decode('utf-8')

    @staticmethod
    def _real_imgs(html):
        """只收真正会发请求的 <img>（有 src）；data-src 懒加载占位不算。"""
        out = []
        for tag in _tag_imgs(html):
            # 🔴 `\bsrc=` 会命中 `data-src=`（`-` 与 `s` 之间有词边界），
            # 首页轮播 2/3 正是 data-src 懒加载占位，不能算真实图片。
            m = re.search(r'(?<![-\w])src="([^"]*)"', tag)
            if m:
                out.append((tag, m.group(1)))
        return out

    def test_every_english_page_image_carries_its_intrinsic_size(self):
        urls = self._urls()
        self.assertGreaterEqual(len(urls), self.MIN_PAGES,
                                '页面清单只剩 %d 条 —— 守卫会空跑' % len(urls))
        missing = []
        checked = 0
        for path in urls:
            for tag, src in self._real_imgs(self._get(path)):
                if not canonical_rel_from_url(src):
                    # media / CDN：没有本地源图可查，按契约保持裸 <img>。
                    self.assertNotRegex(
                        tag, r'\bwidth="\d+"',
                        '%s: %s 没有本地源图，不得凭空生成 width' % (path, src))
                    self.assertNotRegex(
                        tag, r'\bheight="\d+"',
                        '%s: %s 没有本地源图，不得凭空生成 height' % (path, src))
                    continue
                checked += 1
                if not re.search(r'\bwidth="\d+"', tag) or \
                        not re.search(r'\bheight="\d+"', tag):
                    missing.append('%s  %s' % (path, src))
        self.assertGreaterEqual(
            checked, self.MIN_STATIC_IMAGES,
            '只检查到 %d 张静态图 —— 守卫会空跑' % checked)
        self.assertEqual(
            missing, [],
            '%d 张静态 <img> 缺 width/height（CLS 风险）：\n%s'
            % (len(missing), '\n'.join(missing[:10])))

    def test_rendered_dimensions_equal_the_source_pixels(self):
        """属性值必须是源图真实像素，不是估出来的比例。"""
        from PIL import Image

        sizes = {}
        bad = []
        for path in self._urls():
            for tag, src in self._real_imgs(self._get(path)):
                rel = canonical_rel_from_url(src)
                if not rel:
                    continue
                if rel not in sizes:
                    src_path = Path(str(settings.BASE_DIR), 'static', *rel.split('/'))
                    if not src_path.is_file():
                        sizes[rel] = None
                    else:
                        with Image.open(src_path) as im:
                            sizes[rel] = tuple(im.size)
                real = sizes[rel]
                if real is None:
                    bad.append('%s  %s  (源文件不存在)' % (path, rel))
                    continue
                mw = re.search(r'\bwidth="(\d+)"', tag)
                mh = re.search(r'\bheight="(\d+)"', tag)
                got = (int(mw.group(1)) if mw else None,
                       int(mh.group(1)) if mh else None)
                if got != real:
                    bad.append('%s  %s  属性=%sx%s 真实=%dx%d'
                               % (path, rel, got[0], got[1], real[0], real[1]))
        self.assertTrue(sizes, '没有解析到任何静态图 —— 守卫会空跑')
        self.assertEqual(bad, [], 'width/height 与源图不一致：\n%s'
                         % '\n'.join(bad[:10]))
