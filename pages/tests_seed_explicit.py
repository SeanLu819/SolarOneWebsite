"""Guards for the explicit seed sync (2026-12-14).

Why this module exists
----------------------
``pages/seed_sync.py`` used to default to DB → JSON, and every admin save
re-ran that export. Both directions were implicit, so any edit could silently
overwrite ``seed_data.json`` (which carries content only the seed file holds,
e.g. handwritten ``translations.en`` SEO overrides). The contract is now:

* no CLI arguments            → error, nothing is written;
* ``--from-db``               → the only way to write ``seed_data.json``;
* ``--json``                  → regenerate ``pages/seed_data.py`` only, and it
  must not touch content unless ``--repair`` is passed;
* admin save/delete/formset   → cache invalidation only, never an export.

These tests are deliberately in their own module (not ``pages/tests.py``) so
the seed contract can evolve without colliding with broader test churn.
"""
import io
import json
import shutil
import tempfile
from pathlib import Path
from unittest import mock

from django.conf import settings
from django.contrib.admin.sites import AdminSite
from django.test import SimpleTestCase, TestCase

from pages import seed_sync
from pages.admin.siteconfig import SiteConfigAdmin


class CliDirectionTests(SimpleTestCase):
    """No default direction: an explicit mode is mandatory."""

    def test_no_arguments_is_an_error_and_writes_nothing(self):
        """不带参数直接报错退出，且绝不改 seed_data.json。"""
        committed = Path(settings.BASE_DIR) / 'seed_data.json'
        before = committed.read_bytes()
        with self.assertRaises(SystemExit) as ctx:
            seed_sync.main([])
        self.assertEqual(ctx.exception.code, 2, '不带方向参数必须 argparse 报错（退出码 2）')
        self.assertEqual(committed.read_bytes(), before,
                         '不带参数竟然改写了 seed_data.json')

    def test_json_and_from_db_are_mutually_exclusive(self):
        """两个方向不能同时给，避免「到底以谁为准」再次含糊。"""
        with self.assertRaises(SystemExit) as ctx:
            seed_sync.main(['--json', '--from-db'])
        self.assertEqual(ctx.exception.code, 2)

    def test_repair_requires_json_mode(self):
        """``--repair`` 只对 JSON 模式有意义，配 --from-db 必须拒绝。"""
        with self.assertRaises(SystemExit) as ctx:
            seed_sync.main(['--from-db', '--repair'])
        self.assertEqual(ctx.exception.code, 2)


class JsonModeRepairTests(SimpleTestCase):
    """``--json`` 默认只读；封面 / PDF 修复必须显式 ``--repair``。"""

    SLUG = 'demo-project'

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='seedjson_'))
        (self.tmp / 'pages').mkdir(parents=True, exist_ok=True)
        (self.tmp / 'static' / 'images' / 'projects' / self.SLUG).mkdir(parents=True)
        (self.tmp / 'static' / 'images' / 'projects' / self.SLUG / 'cover.webp').write_bytes(b'webp')
        (self.tmp / 'static' / 'files').mkdir(parents=True)
        (self.tmp / 'static' / 'files' / 'demo_project.pdf').write_bytes(b'%PDF-1.4')
        self.seed = self.tmp / 'seed_data.json'
        self.seed.write_text(json.dumps({
            'products': [],
            'projects': [{
                'slug': self.SLUG,
                # Recorded path no longer exists on disk; repair would replace it.
                'image': f'images/projects/{self.SLUG}/missing.webp',
                'pdf_url': '',
            }],
            'news': [],
            'siteconfig': {},
            'productspagecards': [],
        }, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        self.original = self.seed.read_bytes()
        # ``source_file_set`` prefers STATICFILES_DIRS whenever Django settings
        # are configured (the test process), so point it at the temp tree; the
        # real build runs without Django and uses ``base_dir`` itself.
        seed_sync._static_cache = None
        seed_sync._static_cache_base = None
        self._static_patch = mock.patch(
            'pages.seed_sync.source_file_set', self._tmp_static_set)
        self._static_patch.start()
        self.addCleanup(self._static_patch.stop)

    def _tmp_static_set(self, base_dir=None):
        root = self.tmp / 'static'
        return {str(p.relative_to(root)).replace('\\', '/')
                for p in root.rglob('*') if p.is_file()}

    def tearDown(self):
        seed_sync._static_cache = None
        seed_sync._static_cache_base = None
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _generated(self):
        return (self.tmp / 'pages' / 'seed_data.py').read_text(encoding='utf-8')

    def test_default_json_mode_does_not_repair_content(self):
        """不带 --repair：封面保持原路径、pdf_url 不被补齐，JSON 不被改写。"""
        self.assertTrue(seed_sync.sync_seed_from_json(str(self.tmp)))
        self.assertEqual(self.seed.read_bytes(), self.original,
                         'JSON 模式改写了 seed_data.json（它是真源，只能读）')
        py = self._generated()
        self.assertIn(f'images/projects/{self.SLUG}/missing.webp', py,
                      '默认构建竟然改写了项目封面路径')
        self.assertNotIn('files/demo_project.pdf', py,
                         '默认构建竟然补齐了 pdf_url')

    def test_repair_rewrites_cover_and_fills_pdf(self):
        """显式 --repair：封面换成实际存在的图、pdf_url 自动发现，JSON 仍不动。"""
        self.assertTrue(seed_sync.sync_seed_from_json(str(self.tmp), repair=True))
        self.assertEqual(self.seed.read_bytes(), self.original,
                         '--repair 也不允许改写 seed_data.json')
        py = self._generated()
        self.assertIn(f'images/projects/{self.SLUG}/cover.webp', py,
                      '--repair 未修复失效的封面路径')
        self.assertIn('files/demo_project.pdf', py,
                      '--repair 未补齐可发现的 PDF')


class AdminSaveDoesNotExportTests(TestCase):
    """admin 保存 / 删除 / 内联保存都只清缓存，不再隐式导出 seed。"""

    SENTINEL = '{"sentinel": true}\n'

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='seedadmin_'))
        (self.tmp / 'pages').mkdir(parents=True, exist_ok=True)
        self.seed = self.tmp / 'seed_data.json'
        self.seed.write_text(self.SENTINEL, encoding='utf-8')

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _assert_untouched(self):
        self.assertEqual(self.seed.read_text(encoding='utf-8'), self.SENTINEL,
                         'admin 保存改写了 seed_data.json —— 隐式导出被加回来了')
        self.assertFalse((self.tmp / 'pages' / 'seed_data.py').exists(),
                         'admin 保存重新生成了 pages/seed_data.py')

    def test_admin_save_does_not_rewrite_seed_json(self):
        """端到端：SiteConfigAdmin.save_model 不动已提交的 seed_data.json。"""
        from pages.models import SiteConfig
        with self.settings(BASE_DIR=str(self.tmp)):
            cfg = SiteConfig.objects.first() or SiteConfig()
            cfg.meta_title = 'QA-PROBE-EXPLICIT-SEED'
            cfg.save()
            SiteConfigAdmin(SiteConfig, AdminSite()).save_model(None, cfg, None, False)
        self._assert_untouched()

    def test_admin_save_does_not_call_seed_export(self):
        """连导出函数都不应被调用（防止改成「先算后写」的变体）。"""
        obj = mock.MagicMock()
        with mock.patch('pages.seed_sync.sync_seed_from_db') as m_db, \
                mock.patch('pages.seed_sync.sync_seed_from_json') as m_json, \
                self.settings(BASE_DIR=str(self.tmp)):
            from pages.models import SiteConfig
            SiteConfigAdmin(SiteConfig, AdminSite()).save_model(None, obj, None, False)
        self.assertFalse(m_db.called, 'admin 保存又调用了 sync_seed_from_db')
        self.assertFalse(m_json.called, 'admin 保存又调用了 sync_seed_from_json')


class SeedStaticLookupSingleSourceTests(SimpleTestCase):
    """目录列举与单文件存在性必须同源（只认真源 ``static/``）。

    🔴 v1.10.47：``seed_sync._list_static_dir`` 曾经先查 ``STATIC_ROOT``
    （``staticfiles/`` 里上一轮 collectstatic 的快照）并在第一个存在的目录上
    ``break``，而 ``_static_file_exists`` 只认真源 —— 同一轮里两个口径打架时，
    产品卡会挑中只在快照里存在的旧封面名，seed 写入幽灵路径，线上 404。
    """

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='seedstatic_'))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.source = self.tmp / 'static'
        self.snapshot = self.tmp / 'staticfiles'
        (self.source / 'images' / 'products' / 'demo').mkdir(parents=True)
        (self.snapshot / 'images' / 'products' / 'demo').mkdir(parents=True)
        (self.source / 'images' / 'products' / 'demo' / 'fresh.webp').write_bytes(b'x')
        (self.snapshot / 'images' / 'products' / 'demo' / 'stale.webp').write_bytes(b'x')

    def _settings(self, **kwargs):
        seed_sync._static_cache = None
        seed_sync._static_cache_base = None
        self.addCleanup(setattr, seed_sync, '_static_cache', None)
        self.addCleanup(setattr, seed_sync, '_static_cache_base', None)
        return self.settings(**kwargs)

    def test_listing_ignores_the_static_root_snapshot(self):
        with self._settings(STATICFILES_DIRS=[str(self.source)],
                            STATIC_ROOT=str(self.snapshot)):
            listed = seed_sync._list_static_dir('images/products/demo/')
        self.assertEqual(
            listed, ['fresh.webp'],
            '目录列举命中 staticfiles/ 快照（应只认真源 static/）')

    def test_listing_and_existence_agree(self):
        with self._settings(STATICFILES_DIRS=[str(self.source)],
                            STATIC_ROOT=str(self.snapshot)):
            listed = seed_sync._list_static_dir('images/products/demo')
            exists = seed_sync._static_file_exists(
                'images/products/demo/stale.webp')
        self.assertFalse(exists, '存在性判定又看 staticfiles/ 了')
        self.assertNotIn('stale.webp', listed,
                         '目录列举与存在性判定口径不一致（快照里的文件被列出）')


class SeedJsonLineEndingTests(SimpleTestCase):
    """``--from-db`` 写出的 seed_data.json 必须 CRLF-only，与平台无关。

    🔴 v1.10.47：写盘原来用文本模式，行尾由平台决定 —— Windows 上恰好是 CRLF，
    Linux/CI 上 ``--from-db`` 会写成 LF，一次导出就把整文件行尾翻转（diff 变
    全文件改写，字节往返校验也随之失败）。守卫在调用期间把 ``open`` 换成
    POSIX 文本模式（行尾不翻译）来模拟 Linux：文本模式的旧实现会因此写出裸
    LF 而失败，显式二进制写 CRLF 的实现不受影响。
    """

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='seedcrlf_'))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        (self.tmp / 'pages').mkdir()

    def test_json_is_written_with_crlf_on_every_platform(self):
        seed = {'products': [{'slug': 'demo', 'name': 'line one\nline two'}]}
        real_open = io.open

        def posix_text_mode(file, mode='r', *args, **kwargs):
            if 'b' not in mode and 'newline' not in kwargs:
                kwargs['newline'] = '\n'
            return real_open(file, mode, *args, **kwargs)

        with mock.patch('builtins.open', new=posix_text_mode):
            seed_sync._write_seed_files(
                seed, base_dir=str(self.tmp), write_json=True)

        raw = (self.tmp / 'seed_data.json').read_bytes()
        self.assertEqual(
            raw.count(b'\n'), raw.count(b'\r\n'),
            'seed_data.json 里出现了裸 LF —— 写盘又依赖平台行尾了')
        self.assertEqual(
            json.loads(raw.decode('utf-8')), seed,
            '改成 CRLF 写盘后 JSON 内容发生了变化')

