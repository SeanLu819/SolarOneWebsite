"""Guards for the reliability trio — Sentry gating + contact failure alerting
(2026-12-16).

Part 1 — Sentry must be *inert by default*:
  * no ``SENTRY_DSN`` => no ``init()`` call, no exception (a monitoring vendor
    must never be able to take the site down);
  * with a DSN, the init kwargs are the contract (traces off by default,
    environment from VERCEL_ENV/DJANGO_ENV, release = APP_VERSION, PII off);
  * an unimportable/broken SDK degrades silently (returns False).

Part 2 — a lost lead must be visible:
  * one structured error line per failed delivery, without the visitor's email
    in plaintext (domain + hash only);
  * one alert per *consecutive*-failure streak at the threshold — not one per
    failure, and not zero because the counter was reset too eagerly;
  * success resets the streak;
  * an unset/failing webhook never raises (log-only degradation).
"""
import os
import sys
import types
from unittest import mock

from django.core.cache import cache
from django.test import Client, SimpleTestCase, TestCase
from django.test.utils import override_settings

from pages import alerts
from pages.models import ContactMessage
from pages.views.views_contact import _send_contact_notification
from solarone.settings import _init_sentry

FAKE_DSN = 'https://publickey@o0.ingest.sentry.io/1234'


class _FakeWebhookResponse:
    """Minimal context-manager stand-in for urlopen()'s return value."""

    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        return False


class SentryInitTests(SimpleTestCase):
    """``solarone.settings._init_sentry`` must be fully env-gated."""

    def _fake_sentry(self):
        """Install a fake ``sentry_sdk`` and return ``(init_calls, integration)``."""
        init_calls = []
        integration = object()
        sdk = types.ModuleType('sentry_sdk')
        sdk.init = lambda **kwargs: init_calls.append(kwargs)
        integrations_pkg = types.ModuleType('sentry_sdk.integrations')
        django_mod = types.ModuleType('sentry_sdk.integrations.django')
        django_mod.DjangoIntegration = lambda: integration
        patcher = mock.patch.dict(sys.modules, {
            'sentry_sdk': sdk,
            'sentry_sdk.integrations': integrations_pkg,
            'sentry_sdk.integrations.django': django_mod,
        })
        patcher.start()
        self.addCleanup(patcher.stop)
        return init_calls, integration

    def test_missing_dsn_skips_init(self):
        init_calls, _ = self._fake_sentry()
        with mock.patch.dict(os.environ, {'SENTRY_DSN': ''}):
            self.assertFalse(_init_sentry())
        self.assertEqual(init_calls, [], '没有 DSN 时绝不能 init（会白烧配额/发空事件）')

    def test_whitespace_dsn_is_treated_as_unset(self):
        init_calls, _ = self._fake_sentry()
        with mock.patch.dict(os.environ, {'SENTRY_DSN': '   '}):
            self.assertFalse(_init_sentry())
        self.assertEqual(init_calls, [])

    def test_missing_sdk_degrades_without_raising(self):
        """DSN set but the package is absent (trimmed deploy) => no crash."""
        with mock.patch.dict(os.environ, {'SENTRY_DSN': FAKE_DSN}), \
                mock.patch.dict(sys.modules, {'sentry_sdk': None}):
            with self.assertLogs('solarone', level='WARNING') as logs:
                self.assertFalse(_init_sentry())
        self.assertIn('not importable', '\n'.join(logs.output))

    def test_fake_dsn_passes_the_documented_init_kwargs(self):
        init_calls, integration = self._fake_sentry()
        env = {
            'SENTRY_DSN': FAKE_DSN,
            'VERCEL_ENV': 'production',
            'SENTRY_TRACES_SAMPLE_RATE': '',
        }
        with mock.patch.dict(os.environ, env):
            os.environ.pop('DJANGO_ENV', None)
            self.assertTrue(_init_sentry())
        self.assertEqual(len(init_calls), 1)
        kwargs = init_calls[0]
        self.assertEqual(kwargs['dsn'], FAKE_DSN)
        self.assertEqual(kwargs['traces_sample_rate'], 0,
                         '性能采样必须默认 0，否则免费配额会被打满')
        self.assertEqual(kwargs['environment'], 'production')
        self.assertTrue(kwargs['release'], 'release 必须带上 APP_VERSION')
        self.assertFalse(kwargs['send_default_pii'],
                         '访客邮箱属于 PII，禁止默认上报')
        self.assertEqual(kwargs['integrations'], [integration],
                         '必须启用 Django 集成')

    def test_django_env_is_the_fallback_environment_name(self):
        init_calls, _ = self._fake_sentry()
        with mock.patch.dict(os.environ, {'SENTRY_DSN': FAKE_DSN,
                                          'DJANGO_ENV': 'staging'}):
            os.environ.pop('VERCEL_ENV', None)
            self.assertTrue(_init_sentry())
        self.assertEqual(init_calls[0]['environment'], 'staging')

    def test_sample_rate_is_env_overridable(self):
        init_calls, _ = self._fake_sentry()
        with mock.patch.dict(os.environ, {'SENTRY_DSN': FAKE_DSN,
                                          'SENTRY_TRACES_SAMPLE_RATE': '0.05'}):
            self.assertTrue(_init_sentry())
        self.assertEqual(init_calls[0]['traces_sample_rate'], 0.05)

    def test_garbage_sample_rate_falls_back_to_zero(self):
        """A typo in a monitoring env var must not break startup."""
        init_calls, _ = self._fake_sentry()
        with mock.patch.dict(os.environ, {'SENTRY_DSN': FAKE_DSN,
                                          'SENTRY_TRACES_SAMPLE_RATE': 'lots'}):
            self.assertTrue(_init_sentry())
        self.assertEqual(init_calls[0]['traces_sample_rate'], 0)

    def test_broken_init_never_propagates(self):
        sdk = types.ModuleType('sentry_sdk')

        def boom(**kwargs):
            raise RuntimeError('sentry down')

        sdk.init = boom
        django_mod = types.ModuleType('sentry_sdk.integrations.django')
        django_mod.DjangoIntegration = lambda: object()
        with mock.patch.dict(sys.modules, {
                'sentry_sdk': sdk,
                'sentry_sdk.integrations': types.ModuleType('sentry_sdk.integrations'),
                'sentry_sdk.integrations.django': django_mod,
        }), mock.patch.dict(os.environ, {'SENTRY_DSN': FAKE_DSN}):
            with self.assertLogs('solarone', level='WARNING') as logs:
                self.assertFalse(_init_sentry())
        self.assertIn('Sentry init failed', '\n'.join(logs.output))


class ContactFailureAlertTests(TestCase):
    """Streak counting, one-alert-per-streak, and PII-free structured logging."""

    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)

    def _record(self, email='jane@example.com', **kwargs):
        payload = {
            'source_page': '/contact/',
            'product_name': 'FL6M',
            'reason': 'SMTPAuthenticationError',
            'email': email,
        }
        payload.update(kwargs)
        return alerts.record_delivery_failure(**payload)

    def test_single_failure_counts_but_does_not_alert(self):
        with override_settings(ALERT_WEBHOOK_URL='https://hooks.example/alerts'), \
                mock.patch('pages.alerts.urllib.request.urlopen') as urlopen:
            self.assertEqual(self._record(), 1)
        self.assertEqual(urlopen.call_count, 0, '第一次失败不该告警（阈值默认 3）')
        self.assertEqual(cache.get(alerts.FAILURE_STREAK_KEY), 1)

    def test_threshold_fires_exactly_one_alert(self):
        with override_settings(ALERT_WEBHOOK_URL='https://hooks.example/alerts'), \
                mock.patch('pages.alerts.urllib.request.urlopen') as urlopen:
            urlopen.return_value = _FakeWebhookResponse()
            for _ in range(5):
                self._record()
        self.assertEqual(urlopen.call_count, 1,
                         '连续失败 5 次只能告警一次（每次失败都告警会变成噪声）')

    def test_success_resets_the_streak(self):
        with override_settings(ALERT_WEBHOOK_URL='https://hooks.example/alerts'), \
                mock.patch('pages.alerts.urllib.request.urlopen') as urlopen:
            urlopen.return_value = _FakeWebhookResponse()
            self._record()
            self._record()
            alerts.record_delivery_success()
            self.assertIsNone(cache.get(alerts.FAILURE_STREAK_KEY))
            # A new streak has to start from zero and alert again on its own 3rd.
            self._record()
            self._record()
            self.assertEqual(urlopen.call_count, 0)
            self._record()
        self.assertEqual(urlopen.call_count, 1,
                         '清零后重新累计到阈值必须再告警一次')

    def test_unconfigured_webhook_is_log_only_and_never_raises(self):
        with override_settings(ALERT_WEBHOOK_URL=''), \
                mock.patch('pages.alerts.urllib.request.urlopen') as urlopen:
            with self.assertLogs('pages.alerts', level='ERROR') as logs:
                for _ in range(4):
                    self._record()
        self.assertEqual(urlopen.call_count, 0, '未配置 webhook 时不得发起任何网络请求')
        self.assertIn('no_webhook_configured', '\n'.join(logs.output))

    def test_failing_webhook_is_swallowed(self):
        with override_settings(ALERT_WEBHOOK_URL='https://hooks.example/alerts'), \
                mock.patch('pages.alerts.urllib.request.urlopen',
                           side_effect=OSError('connection refused')):
            with self.assertLogs('pages.alerts', level='WARNING') as logs:
                for _ in range(3):
                    self._record()
        self.assertIn('alert.webhook_failed', '\n'.join(logs.output))

    def test_logs_never_contain_the_visitor_email(self):
        with override_settings(ALERT_WEBHOOK_URL=''):
            with self.assertLogs('pages.alerts', level='ERROR') as logs:
                self._record(email='Jane.Buyer@Example.COM')
        output = '\n'.join(logs.output)
        self.assertNotIn('jane', output.lower(), '日志里出现了访客邮箱明文')
        self.assertNotIn('buyer', output.lower(), '日志里出现了访客邮箱明文')
        self.assertIn('email_domain=example.com', output,
                      '至少要保留域名（运营需要判断线索来源）')
        self.assertIn('email_hash=', output)

    def test_log_carries_source_page_product_and_reason(self):
        with override_settings(ALERT_WEBHOOK_URL=''):
            with self.assertLogs('pages.alerts', level='ERROR') as logs:
                self._record(source_page='/fr/contact/', product_name='FL9M-RGBW',
                             reason='SMTPServerDisconnected')
        line = '\n'.join(logs.output)
        self.assertIn('source_page=/fr/contact/', line)
        self.assertIn('product=FL9M-RGBW', line)
        self.assertIn('reason=SMTPServerDisconnected', line)

    def test_alert_payload_is_pii_free_and_carries_the_context(self):
        with override_settings(ALERT_WEBHOOK_URL='https://hooks.example/alerts'), \
                mock.patch('pages.alerts.urllib.request.urlopen') as urlopen:
            urlopen.return_value = _FakeWebhookResponse()
            with self.assertLogs('pages.alerts', level='ERROR'):
                self._record()
                self._record()
                self._record()
        self.assertEqual(urlopen.call_count, 1)
        request = urlopen.call_args[0][0]
        self.assertEqual(urlopen.call_args[1]['timeout'],
                         alerts.settings.ALERT_WEBHOOK_TIMEOUT)
        body = request.data.decode('utf-8')
        self.assertNotIn('jane', body.lower())
        self.assertNotIn('buyer', body.lower())
        import json
        payload = json.loads(body)
        self.assertEqual(payload['kind'], 'contact_delivery_failure')
        self.assertEqual(payload['streak'], 3)
        self.assertEqual(payload['threshold'], 3)
        self.assertEqual(payload['source_page'], '/contact/')
        self.assertEqual(payload['product'], 'FL6M')
        self.assertEqual(payload['email_domain'], 'example.com')
        self.assertIn('release', payload)

    def test_threshold_is_env_tunable(self):
        with override_settings(ALERT_WEBHOOK_URL='https://hooks.example/alerts',
                               CONTACT_ALERT_FAILURE_THRESHOLD=2), \
                mock.patch('pages.alerts.urllib.request.urlopen') as urlopen:
            urlopen.return_value = _FakeWebhookResponse()
            self._record()
            self.assertEqual(urlopen.call_count, 0)
            self._record()
        self.assertEqual(urlopen.call_count, 1)


class ContactViewFailureWiringTests(TestCase):
    """``_send_contact_notification`` must report every lost lead to pages.alerts."""

    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)

    def _message(self, **kwargs):
        data = {
            'name': 'Jane Buyer',
            'email': 'jane@example.com',
            'phone': '',
            'message': 'Please quote 20 sets.',
            'subject': 'FL6M',
        }
        data.update(kwargs)
        return ContactMessage.objects.create(**data)

    def test_smtp_failure_is_recorded_with_the_exception_type(self):
        msg = self._message()
        with override_settings(CONTACT_NOTIFY_EMAIL='sales@solaronelighting.com'), \
                mock.patch('django.core.mail.send_mail',
                           side_effect=ConnectionRefusedError('smtp down')):
            with self.assertLogs('pages.alerts', level='ERROR') as logs:
                ok = _send_contact_notification(msg, source_page='/contact/')
        self.assertFalse(ok)
        line = '\n'.join(logs.output)
        self.assertIn('reason=ConnectionRefusedError', line)
        self.assertIn('product=FL6M', line)
        self.assertIn('streak=1', line)

    def test_missing_notify_address_is_recorded_as_its_own_reason(self):
        msg = self._message()
        with override_settings(CONTACT_NOTIFY_EMAIL='', IS_VERCEL=False):
            with self.assertLogs('pages.alerts', level='ERROR') as logs:
                ok = _send_contact_notification(msg, source_page='/contact/')
        self.assertFalse(ok)
        self.assertIn('reason=notify_email_unset', '\n'.join(logs.output))

    def test_successful_send_clears_the_streak(self):
        msg = self._message()
        cache.set(alerts.FAILURE_STREAK_KEY, 2, timeout=60)
        with override_settings(CONTACT_NOTIFY_EMAIL='sales@solaronelighting.com',
                               EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend'):
            self.assertTrue(_send_contact_notification(msg, source_page='/contact/'))
        self.assertIsNone(cache.get(alerts.FAILURE_STREAK_KEY),
                          '投递成功后必须清零连续失败计数')

    def test_three_failed_submissions_fire_one_webhook_alert(self):
        """End-to-end through the view: the alert is what an operator actually gets."""
        data = {
            'name': 'Jane Buyer',
            'email': 'jane@example.com',
            'phone': '',
            'message': 'Please quote 20 sets.',
            'product_name': 'FL6M',
        }
        with override_settings(
                CONTACT_NOTIFY_EMAIL='sales@solaronelighting.com',
                ALERT_WEBHOOK_URL='https://hooks.example/alerts',
                CONTACT_RATE_LIMIT=10,
                EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend'), \
                mock.patch('django.core.mail.send_mail',
                           side_effect=OSError('smtp down')), \
                mock.patch('pages.alerts.urllib.request.urlopen') as urlopen:
            urlopen.return_value = _FakeWebhookResponse()
            for _ in range(3):
                Client().post('/contact/', data, HTTP_HOST='localhost')
        self.assertEqual(urlopen.call_count, 1)
        body = urlopen.call_args[0][0].data.decode('utf-8')
        self.assertIn('contact_delivery_failure', body)
        self.assertNotIn('jane@example.com', body)
        self.assertEqual(ContactMessage.objects.filter(email='jane@example.com').count(), 3)
