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
"""
import os
import shutil
import tempfile

from django.test import TestCase, override_settings

from pages.models import Product, sync_product_on_save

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
