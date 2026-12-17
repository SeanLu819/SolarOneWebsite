"""SiteConfig serializer type-safety guards (2026-12-15).

``pages/seed_sync._siteconfig_to_dict`` used to stringify every value with
``str(val) if val else ''``. For the all-text SiteConfig of today that was
harmless, but it collapses ``False`` and ``0`` into ``''`` — the moment a
BooleanField / IntegerField开关 lands in SiteConfig, an admin toggling it off
would bake an empty string into the build artifact instead of ``false``/``0``.

These tests pin the precondition fix:

* a throwaway model with Boolean/Integer/Float/Decimal fields goes
  DB → dict → JSON (CRLF, same writer as ``--from-db``) → dict and the values
  keep their type (``False is not ''``, ``0 is not ''``);
* the real SiteConfig still round-trips byte-for-byte (CRLF-only) and every
  value is still a plain string — the fix must not reshuffle existing content.
"""
import inspect
import json
import shutil
import tempfile
from decimal import Decimal
from importlib import import_module
from pathlib import Path

from django.db import connection, models
from django.test import SimpleTestCase, TestCase, TransactionTestCase
from django.test.utils import isolate_apps

from pages import seed_sync


def _dump_like_seed_writer(payload):
    """Same bytes ``_write_seed_files`` produces for ``seed_data.json``."""
    text = json.dumps(payload, ensure_ascii=False, indent=2) + '\n'
    return text.replace('\n', '\r\n').encode('utf-8')


@isolate_apps('pages')
class SiteConfigTypePreservationTests(TransactionTestCase):
    """Boolean/Integer/Float/Decimal values must survive the export typed."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()

        class TypeProbe(models.Model):
            flag = models.BooleanField(default=False)
            count = models.IntegerField(default=0)
            ratio = models.FloatField(default=0.0)
            price = models.DecimalField(
                max_digits=8, decimal_places=2, default=Decimal('0'))
            note = models.CharField(max_length=50, blank=True, default='')
            nullable = models.IntegerField(null=True, blank=True)

            class Meta:
                app_label = 'pages'

        cls.model = TypeProbe
        with connection.schema_editor() as editor:
            editor.create_model(TypeProbe)

    @classmethod
    def tearDownClass(cls):
        with connection.schema_editor() as editor:
            editor.delete_model(cls.model)
        super().tearDownClass()

    def _export(self):
        return seed_sync._siteconfig_to_dict(model=self.model)

    def test_false_and_zero_are_not_collapsed_to_empty_string(self):
        self.model.objects.create(flag=False, count=0, ratio=0.0,
                                  price=Decimal('0'), note='')
        data = self._export()

        self.assertIs(data['flag'], False,
                      "BooleanField(False) 被压成了空串 —— 关掉的开关会变成「未设置」")
        self.assertIsNot(data['flag'], '')
        self.assertEqual(data['count'], 0,
                         'IntegerField(0) 被压成了空串')
        self.assertNotIsInstance(data['count'], str,
                                 'IntegerField 必须导出为数字，不是 "0"')
        self.assertEqual(data['ratio'], 0.0)
        self.assertNotIsInstance(data['ratio'], str,
                                 'FloatField 必须导出为数字')
        # JSON 没有 Decimal 类型：用精确字符串表示，但 0 不能丢。
        self.assertEqual(data['price'], '0.00',
                         "DecimalField(Decimal('0')) 被压成了空串（0 是 falsy）")
        self.assertEqual(data['note'], '', '空文本字段仍应导出为空串')

    def test_values_survive_json_round_trip_with_their_type(self):
        self.model.objects.create(flag=False, count=0, ratio=0.0,
                                  price=Decimal('0'), note='')
        payload = _dump_like_seed_writer({'siteconfig': self._export()})
        decoded = json.loads(payload.decode('utf-8'))['siteconfig']

        self.assertIs(decoded['flag'], False)
        self.assertIsNot(decoded['flag'], '')
        self.assertEqual(decoded['count'], 0)
        self.assertNotIsInstance(decoded['count'], str)
        self.assertIsInstance(decoded['ratio'], float)
        self.assertEqual(decoded['price'], '0.00')

    def test_true_and_nonzero_keep_their_type(self):
        self.model.objects.create(flag=True, count=7, ratio=1.5,
                                  price=Decimal('12.30'), note='kept')
        data = self._export()
        self.assertIs(data['flag'], True)
        self.assertEqual(data['count'], 7)
        self.assertNotIsInstance(data['count'], str)
        self.assertEqual(data['ratio'], 1.5)
        self.assertEqual(data['price'], '12.30')

    def test_missing_value_still_becomes_empty_string(self):
        """``None`` 是唯一允许落成 ``''`` 的情况。"""
        self.model.objects.create(flag=False, count=0, ratio=0.0,
                                  price=Decimal('0'), note='', nullable=None)
        data = self._export()
        self.assertEqual(data['nullable'], '')
        self.assertIsNot(data['count'], '')


class RealSiteConfigRoundTripTests(TestCase):
    """真实 SiteConfig：类型修复不得改变现有文本字段的字节结构。"""

    def test_defaults_stay_strings_and_survive_crlf_json(self):
        from pages.models import SiteConfig

        SiteConfig.objects.create()
        data = seed_sync._siteconfig_to_dict()
        self.assertTrue(data, 'SiteConfig 导出为空 —— 序列化器没有工作')

        for name, value in data.items():
            self.assertIsInstance(
                value, str,
                f'{name} 不是字符串：当前 SiteConfig 全是文本字段，'
                '类型分支不应影响它们')

        tmp = Path(tempfile.mkdtemp(prefix='seedtypes_'))
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        (tmp / 'pages').mkdir()
        seed_sync._write_seed_files({'siteconfig': data},
                                    base_dir=str(tmp), write_json=True)

        raw = (tmp / 'seed_data.json').read_bytes()
        self.assertEqual(
            raw.count(b'\n'), raw.count(b'\r\n'),
            'seed_data.json 出现裸 LF —— 往返写盘又依赖平台行尾了')
        self.assertEqual(
            json.loads(raw.decode('utf-8')), {'siteconfig': data},
            'dict → JSON → dict 往返后内容发生了变化')


class DatabaseGuardSkipOrderTests(SimpleTestCase):
    """条件跳过的 DB 守卫必须在 ``super().setUpClass()`` 之前 Skip。

    🔴 2026-12-17 CI（1dff393）实测：``TestCase.setUpClass`` 先调 super() 开启
    类级 ``cls_atomics``，而 unittest 对 setUpClass 抛出的 SkipTest **不会**再调
    ``tearDownClass`` —— 事务留在连接上。CI 没有 ``db.sqlite3``，几个 DB 守卫
    挨个跳过之后，``SiteConfigTypePreservationTests`` 的 ``schema_editor()``
    就因 ``PRAGMA foreign_keys = OFF`` 落在未结束的事务里抛 NotSupportedError。
    本地有 db.sqlite3 不会触发，所以这条守卫只查源码顺序，不真跑一遍（真跑会泄漏）。
    """

    GUARDS = (
        ('pages.tests_cert_images', 'CertDatabasePathTests'),
        ('pages.tests_image_seo_p3', 'StaleGalleryAltTests'),
        ('pages.tests_image_seo_p3', 'DbAndSeedAltParityTests'),
    )

    def test_skip_happens_before_entering_class_atomics(self):
        for module_name, class_name in self.GUARDS:
            cls = getattr(import_module(module_name), class_name)
            source = inspect.getsource(cls.setUpClass)
            self.assertIn('unittest.SkipTest', source,
                          f'{class_name} 不再按条件 skip？守卫清单需要更新')
            self.assertLess(
                source.index('raise unittest.SkipTest'),
                source.index('super().setUpClass()'),
                f'{class_name}.setUpClass 先调了 super() 再 Skip —— '
                '类级 atomic 会泄漏，CI 上的 schema_editor 守卫会假红')
