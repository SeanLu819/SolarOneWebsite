"""Guard the collectstatic-vs-runtime severity split for the missing-manifest log.

Vercel build.sh generates ``pages/static_index_data.py`` in step 2.5 — AFTER
collectstatic (step 2). So during collectstatic the manifest is empty by design;
logging that as ERROR polluted every build log and trained operators to ignore
it. At runtime the same condition is a real incident (v1.5.4 whole-site 500)
and must stay ERROR.

Both assertions patch the two manifest sources to empty and drive the real
``load_manifest()`` so the severity decision is exercised, not just string-matched.
"""
import logging
from unittest import mock

from django.contrib.staticfiles.storage import ManifestStaticFilesStorage
from django.test import SimpleTestCase

from pages import storage


class StorageManifestLogSeverityTests(SimpleTestCase):
    """The missing-manifest log is DEBUG at build time, ERROR at runtime."""

    def _load_with_empty_manifest(self, argv):
        """Call the real load_manifest() with both manifest sources empty."""
        with mock.patch.object(storage.sys, 'argv', argv), \
             mock.patch.object(storage, 'bundled_hashed_files', return_value={}), \
             mock.patch.object(ManifestStaticFilesStorage, 'load_manifest',
                               return_value=({}, '')):
            with self.assertLogs('pages.storage', level='DEBUG') as captured:
                result = storage.BundledManifestStaticFilesStorage().load_manifest()
        return result, captured.records

    def test_collectstatic_missing_manifest_is_debug_not_error(self):
        result, records = self._load_with_empty_manifest(
            ['manage.py', 'collectstatic', '--noinput'])
        self.assertEqual(result, ({}, ''))
        relevant = [r for r in records if 'no static manifest available' in r.getMessage()]
        self.assertTrue(relevant, 'the missing-manifest condition must still be logged')
        self.assertTrue(all(r.levelno == logging.DEBUG for r in relevant),
                        'collectstatic build-time noise must be DEBUG, got %s'
                        % [r.levelno for r in relevant])
        self.assertFalse(any(r.levelno >= logging.ERROR for r in relevant),
                         'collectstatic must not emit ERROR for the expected transient')

    def test_runtime_missing_manifest_is_error(self):
        result, records = self._load_with_empty_manifest(['manage.py', 'runserver'])
        self.assertEqual(result, ({}, ''))
        relevant = [r for r in records if 'no static manifest available' in r.getMessage()]
        self.assertTrue(relevant, 'the missing-manifest condition must still be logged')
        self.assertTrue(all(r.levelno == logging.ERROR for r in relevant),
                        'runtime missing manifest must stay ERROR, got %s'
                        % [r.levelno for r in relevant])

    def test_collectstatic_detection_is_exact_command_only(self):
        with mock.patch.object(storage.sys, 'argv', ['manage.py', 'collectstatic']):
            self.assertTrue(storage._is_collectstatic_command())
        with mock.patch.object(storage.sys, 'argv', ['manage.py', 'runserver']):
            self.assertFalse(storage._is_collectstatic_command())
        with mock.patch.object(storage.sys, 'argv', ['manage.py', 'collectstatic_x']):
            self.assertFalse(storage._is_collectstatic_command())
        # A path-like argument must not match the exact command token.
        with mock.patch.object(storage.sys, 'argv', ['manage.py', '/x/collectstatic']):
            self.assertFalse(storage._is_collectstatic_command())
