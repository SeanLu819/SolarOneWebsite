"""Guards for the product image sync (``Product`` post_save signal), v1.10.48.

``_sync_project_media_to_static`` got its "never prune when nothing resolved"
guard in v1.10.25 (``if current_dest_names:``); the product signal kept calling
the prune unconditionally. A save that resolved no image at all — fresh DB,
wiped ``media/``, DB row pointing at a deleted upload — therefore removed every
file in ``static/images/products/<slug>/``, including the committed static
copies that never had a media counterpart (e.g. ``m-series/rt200-m.webp``).
The pruned files are git-tracked content, so the page 404s until someone
notices the diff.

Both halves of the contract are guarded here:

1. an empty resolution set must not prune anything;
2. a pass that *did* resolve an image must still prune the genuinely stale
   files (the guard must not turn the prune off).

The same contract applies to the products-page cards: all card images share one
directory (``static/images/products_page/``), so an unconditional prune with an
empty ``current_names`` set wipes every committed card image at once.
"""
import os
import shutil
import tempfile

from django.test import TestCase, override_settings

from pages.models import (
    Product,
    _build_media_protected_set,
    _sync_ppc_media_to_static,
    sync_product_on_save,
)

SLUG = 'qa-product-sync'


class ProductImageSyncPruneGuardTests(TestCase):
    def setUp(self):
        tmp = tempfile.mkdtemp(prefix='productsync_')
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        self.tmp = tmp
        self.static_dir = os.path.join(
            tmp, 'static', 'images', 'products', SLUG)
        self.media_dir = os.path.join(tmp, 'media')
        os.makedirs(self.static_dir)
        os.makedirs(os.path.join(self.media_dir, 'products'))
        patcher = override_settings(BASE_DIR=tmp, MEDIA_ROOT=self.media_dir)
        patcher.enable()
        self.addCleanup(patcher.disable)

    # -- helpers -------------------------------------------------------
    def _put_static(self, name, payload=b'x'):
        path = os.path.join(self.static_dir, name)
        with open(path, 'wb') as fh:
            fh.write(payload)
        return path

    def _put_media(self, rel, payload=b'x'):
        path = os.path.join(self.media_dir, rel.replace('/', os.sep))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'wb') as fh:
            fh.write(payload)
        return path

    def _make_product(self, **kwargs):
        return Product.objects.create(
            slug=SLUG, name='QA Product', category='AREA_SITE',
            description='d', **kwargs)

    def _exists(self, name):
        return os.path.isfile(os.path.join(self.static_dir, name))

    # -- 1. empty resolution set ⇒ no prune ----------------------------
    def test_save_without_resolvable_images_keeps_committed_static_copies(self):
        """The media tree is empty (or gone): pruning here is data loss.

        ``committed.webp`` exists only under ``static/`` — it is git-tracked
        content with no media counterpart, so no later save can restore it.
        """
        self._put_static('committed.webp', b'keep-me')
        # No media file and no image field set on the product.
        self._make_product()
        self.assertTrue(
            self._exists('committed.webp'),
            '保存一个没有可解析图片的 Product 时，剪枝删掉了没有 media 副本的'
            '静态图 —— 空集代表「media 缺失」，不代表「产品没有图」')

    def test_explicitly_saving_with_no_images_keeps_committed_static_copies(self):
        """A second save (no image fields) must behave the same as the first."""
        self._put_static('committed.webp', b'keep-me')
        product = self._make_product()
        product.description = 'edited'
        product.save()
        self.assertTrue(
            self._exists('committed.webp'),
            '重复保存又触发了空集剪枝')

    # -- 2. a real resolution still prunes stale files -----------------
    def test_resolved_image_still_prunes_genuinely_stale_files(self):
        """The guard must not disable the prune for normal saves."""
        self._put_media('products/cover.webp', b'v1')
        self._put_static('stale.webp', b'old')

        product = self._make_product(image='products/cover.webp')
        sync_product_on_save(type(product), product)

        self.assertTrue(self._exists('cover.webp'),
                        '引用的图片没有被复制到 static/')
        self.assertFalse(
            self._exists('stale.webp'),
            '有图片解析成功时，未引用的陈旧文件仍然应该被剪掉 —— '
            '守卫把剪枝整体关掉了')


class ProductsPageCardSyncPruneGuardTests(TestCase):
    """The products-page card sync shares the same prune contract.

    Every card image lives in one directory (``static/images/products_page/``),
    so an unconditional prune with an empty ``current_names`` set does not lose
    one product's images — it wipes the whole card set in a single save.
    """

    def setUp(self):
        tmp = tempfile.mkdtemp(prefix='ppcsync_')
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        self.tmp = tmp
        self.static_dir = os.path.join(tmp, 'static', 'images', 'products_page')
        self.media_dir = os.path.join(tmp, 'media')
        os.makedirs(self.static_dir)
        os.makedirs(os.path.join(self.media_dir, 'products_page'))
        patcher = override_settings(BASE_DIR=tmp, MEDIA_ROOT=self.media_dir)
        patcher.enable()
        self.addCleanup(patcher.disable)

    # -- helpers -------------------------------------------------------
    def _put_static(self, name, payload=b'x'):
        path = os.path.join(self.static_dir, name)
        with open(path, 'wb') as fh:
            fh.write(payload)
        return path

    def _put_media(self, rel, payload=b'x'):
        path = os.path.join(self.media_dir, rel.replace('/', os.sep))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'wb') as fh:
            fh.write(payload)
        return path

    def _make_card(self, image=None):
        from pages.cards import ProductsPageCard
        return ProductsPageCard.objects.create(
            title='QA Card', link_url='/products/', image=image)

    def _exists(self, name):
        return os.path.isfile(os.path.join(self.static_dir, name))

    # -- 1. empty resolution set ⇒ no prune ----------------------------
    def test_sync_without_cards_keeps_committed_card_images(self):
        self._put_static('committed.webp', b'keep-me')
        _sync_ppc_media_to_static()
        self.assertTrue(
            self._exists('committed.webp'),
            '牌卡为空时剪枝把 static/images/products_page/ 清空了 —— '
            '这些是已提交的静态图，media/ 里没有副本可以恢复')

    def test_card_without_an_image_keeps_committed_card_images(self):
        """Saving a card that has no image must not behave like "no cards"."""
        self._put_static('committed.webp', b'keep-me')
        self._make_card()  # post_save → _sync_ppc_media_to_static()
        self.assertTrue(
            self._exists('committed.webp'),
            '保存一张无图牌卡触发了空集剪枝，清空了全部牌卡图')

    # -- 2. a real resolution still prunes stale files -----------------
    def test_resolved_card_image_still_prunes_genuinely_stale_files(self):
        self._put_media('products_page/cover.webp', b'v1')
        self._put_static('stale.webp', b'old')

        self._make_card(image='products_page/cover.webp')

        self.assertTrue(self._exists('cover.webp'),
                        '牌卡引用的图片没有被复制到 static/')
        self.assertFalse(
            self._exists('stale.webp'),
            '有牌卡图解析成功时，未引用的陈旧文件仍然应该被剪掉 —— '
            '守卫把剪枝整体关掉了')

    # -- 3. the media safety net must cover products_page/ --------------
    def test_media_backed_card_image_survives_the_prune(self):
        """牌卡上传落在 ``media/products_page/``，保护集必须覆盖它。

        ``legacy-card.webp`` 没有牌卡引用（不在 ``current_names`` 里），但
        media 侧仍然有同名文件 → 它是可恢复的，剪掉就是 404 且无法再生成。
        旧实现按默认 ``subdir='products'`` 构建保护集，对牌卡恒为空集。
        """
        self._put_media('products_page/cover.webp', b'v1')
        self._put_media('products_page/legacy-card.webp', b'keep-me')
        self._put_static('legacy-card.webp', b'keep-me')

        self._make_card(image='products_page/cover.webp')

        self.assertTrue(
            self._exists('legacy-card.webp'),
            'media/products_page/ 里仍有副本的牌卡图被剪掉了 —— '
            '保护集没有覆盖 products_page/')

    def test_media_missing_card_image_is_still_pruned(self):
        """反过来：media 侧也没有的牌卡图，该剪照剪（保护集不能变成全保护）。"""
        self._put_media('products_page/cover.webp', b'v1')
        self._put_static('orphan.webp', b'old')

        self._make_card(image='products_page/cover.webp')

        self.assertFalse(
            self._exists('orphan.webp'),
            'media 侧也没有的陈旧牌卡图没有被剪掉 —— 保护集把什么都保护了')

    def test_protected_set_covers_both_upload_roots_only(self):
        """``subdir`` 传多个根：两个上传目录都收，其它目录不收。"""
        self._put_media('products/a_abcX123.webp', b'x')
        self._put_media('products_page/b.webp', b'x')
        self._put_media('other/c.webp', b'x')

        got = _build_media_protected_set(
            self.media_dir, ('products', 'products_page'))
        self.assertEqual(got, {'a.webp', 'b.webp'},
                         '保护集没有恰好覆盖 products/ + products_page/（含去哈希）')
        self.assertEqual(_build_media_protected_set(self.media_dir, 'products_page'),
                         {'b.webp'},
                         '传字符串时仍应只扫该目录')


