"""Guards for the project-level LOGGING config (N-45, 2026-12-19).

The config is what makes ``pages.*`` INFO lines visible in Vercel runtime
logs. These guards assert both the settings shape and real startup behaviour
(a fresh process must actually emit an INFO line from a project logger), so a
config that exists but is never wired up cannot pass.
"""
import json
import os
import subprocess
import sys

from django.conf import settings
from django.test import SimpleTestCase


_EXPECTED_LOGGERS = ('django', 'pages', 'solarone')


class LoggingConfigTests(SimpleTestCase):
    def test_logging_shape_is_console_based(self):
        cfg = settings.LOGGING
        self.assertEqual(cfg['version'], 1)
        self.assertFalse(cfg['disable_existing_loggers'])
        self.assertEqual(
            cfg['handlers']['console']['class'], 'logging.StreamHandler')
        self.assertIn(
            settings.LOG_LEVEL,
            ('DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL'),
        )
        for name in _EXPECTED_LOGGERS:
            with self.subTest(logger=name):
                node = cfg['loggers'][name]
                self.assertEqual(node['handlers'], ['console'])
                self.assertEqual(node['level'], settings.LOG_LEVEL)
                self.assertFalse(node['propagate'])

    def test_invalid_log_level_falls_back_to_info(self):
        # External contract: a typo in the env var must not break startup.
        code = '''\
import os
os.environ['LOG_LEVEL'] = 'VERBOSE'
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'solarone.settings')
import django
django.setup()
from django.conf import settings
print('LEVEL=' + settings.LOG_LEVEL)
'''
        env = dict(os.environ)
        env['DJANGO_SETTINGS_MODULE'] = 'solarone.settings'
        proc = subprocess.run(
            [sys.executable, '-c', code],
            capture_output=True, text=True, env=env, timeout=60,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr[-1200:])
        self.assertIn('LEVEL=INFO', proc.stdout.splitlines())

    def test_startup_wires_project_logger_to_console_handler(self):
        code = '''\
import io, json, os
os.environ.pop('LOG_LEVEL', None)
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'solarone.settings')
import django
django.setup()
import logging
log = logging.getLogger('pages.alerts')
chain = []
node = log
while node is not None:
    chain.append(node)
    node = node.parent
handlers = [h for ancestor in chain for h in ancestor.handlers]
buf = io.StringIO()
for h in handlers:
    if getattr(h, 'stream', None) is not None:
        h.stream = buf
log.info('probe-token-logging-config')
print('RESULT=' + json.dumps({
    'handlers': len(handlers),
    'level': log.getEffectiveLevel(),
    'captured': buf.getvalue(),
}))
'''
        env = dict(os.environ)
        env['DJANGO_SETTINGS_MODULE'] = 'solarone.settings'
        env.pop('LOG_LEVEL', None)
        proc = subprocess.run(
            [sys.executable, '-c', code],
            capture_output=True, text=True, env=env, timeout=60,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr[-1200:])
        line = next(
            (x for x in proc.stdout.splitlines() if x.startswith('RESULT=')),
            None,
        )
        self.assertIsNotNone(line, proc.stdout[-1200:])
        data = json.loads(line[len('RESULT='):])
        self.assertGreaterEqual(data['handlers'], 1)
        self.assertLessEqual(data['level'], 20)  # logging.INFO
        self.assertIn('probe-token-logging-config', data['captured'])
        self.assertIn('pages.alerts', data['captured'])
