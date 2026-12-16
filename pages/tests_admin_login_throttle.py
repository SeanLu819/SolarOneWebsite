"""Guards for ``AdminLoginRateLimitMiddleware`` (2026-12-16).

Context: production probe on 2026-12-16 showed five consecutive wrong passwords
against ``/admin/login/`` all returning 200 — no 429, no ``Retry-After``, no
lockout. The middleware adds a per-IP failure counter with progressive delay
and a hard 429 lockout. These tests pin the behaviour that actually matters:

* failures are counted, and the form still renders below the thresholds;
* enough failures produce a 429 + ``Retry-After`` that never reaches the view;
* a successful sign-in clears the counter (no punishment for typos);
* the lockout is scoped to the attacking IP;
* ``GET /admin/login/`` is never throttled;
* the delay ramps up after ``ADMIN_LOGIN_DELAY_AFTER`` and honours the cap;
* the i18n-prefixed path (``/fr/admin/login/``) is throttled too;
* a 403 CSRF rejection is not a credential attempt (no increment);
* the error message is identical for a real and an unknown account.

Mutation self-check (each should turn this module red, verified 2026-12-16):
* drop the ``cache.set(...)`` increment           -> count/lockout tests fail;
* drop the ``cache.delete(key)`` on 302            -> success-clears test fails;
* change ``failures >= max_failures`` to ``> 99``  -> lockout tests fail;
* make the delay ``0``                              -> delay test fails;
* match the path with ``==`` instead of ``endswith`` -> /fr/ test fails.
"""
from unittest import mock

import re

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import Client, TestCase, override_settings

from pages.middleware import admin_login_cache_key

LOGIN_URL = '/admin/login/'
IP = '203.0.113.7'

#: Third failure trips the lockout; the delay threshold is pushed out of the way
#: so these tests never actually sleep.
LOCK_AFTER_3 = dict(
    ADMIN_LOGIN_MAX_FAILURES=3,
    ADMIN_LOGIN_WINDOW=60,
    ADMIN_LOGIN_DELAY_AFTER=99,
)


@override_settings(
    # PBKDF2 (the default) costs ~0.2s per attempt here, and these tests make
    # dozens of failed authentications on purpose — that alone added 25s to the
    # suite before this override. Hashing strength is irrelevant to throttling.
    PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'],
)
class AdminLoginThrottleTests(TestCase):
    def setUp(self):
        # The LocMem counter is process-global: without this, failures from one
        # test would lock 127.0.0.1 for the rest of the suite.
        cache.clear()
        self.addCleanup(cache.clear)

    def _post(self, username='ghost', password='wrong-password', ip=IP,
              path=LOGIN_URL):
        return self.client.post(
            path,
            {'username': username, 'password': password},
            HTTP_HOST='localhost',
            REMOTE_ADDR=ip,
        )

    @override_settings(ADMIN_LOGIN_MAX_FAILURES=99, ADMIN_LOGIN_DELAY_AFTER=99)
    def test_failures_are_counted_and_the_form_still_renders(self):
        for expected in (1, 2, 3):
            response = self._post()
            self.assertEqual(response.status_code, 200)
            self.assertIn('csrfmiddlewaretoken', response.content.decode('utf-8'))
            self.assertEqual(
                cache.get(admin_login_cache_key(IP))['n'], expected)

    @override_settings(**LOCK_AFTER_3)
    def test_lockout_after_threshold_returns_429_with_retry_after(self):
        for _ in range(3):
            self.assertEqual(self._post().status_code, 200)

        response = self._post()
        self.assertEqual(response.status_code, 429)
        retry_after = int(response['Retry-After'])
        self.assertGreaterEqual(retry_after, 1)
        self.assertLessEqual(retry_after, 60)
        # The locked request must never reach the login view: no form, no token.
        body = response.content.decode('utf-8')
        self.assertNotIn('<form', body)
        self.assertNotIn('csrfmiddlewaretoken', body)
        # And it stays locked, the counter does not keep growing past the cap.
        self.assertEqual(self._post().status_code, 429)
        self.assertEqual(cache.get(admin_login_cache_key(IP))['n'], 3)

    @override_settings(**LOCK_AFTER_3)
    def test_lockout_is_scoped_to_the_attacking_ip(self):
        for _ in range(3):
            self._post(ip='198.51.100.9')
        self.assertEqual(self._post(ip='198.51.100.9').status_code, 429)
        self.assertEqual(self._post(ip='198.51.100.10').status_code, 200)

    @override_settings(**LOCK_AFTER_3)
    def test_get_login_page_is_never_throttled(self):
        for _ in range(3):
            self._post()
        self.assertEqual(self._post().status_code, 429)

        for _ in range(3):
            response = self.client.get(
                LOGIN_URL, HTTP_HOST='localhost', REMOTE_ADDR=IP)
            self.assertEqual(response.status_code, 200)
            self.assertIn('csrfmiddlewaretoken', response.content.decode('utf-8'))

    @override_settings(**LOCK_AFTER_3)
    def test_successful_login_clears_the_failure_counter(self):
        user = get_user_model().objects.create_superuser(
            'realadmin', 'real@test.local', 'correct-horse-battery')
        self.assertEqual(self._post(username=user.username).status_code, 200)
        self.assertEqual(self._post(username=user.username).status_code, 200)
        self.assertEqual(cache.get(admin_login_cache_key(IP))['n'], 2)

        response = self._post(
            username=user.username, password='correct-horse-battery')
        self.assertEqual(response.status_code, 302)
        self.assertIsNone(cache.get(admin_login_cache_key(IP)))

        # Counter really restarted: two fresh failures do not trip the lockout.
        self.assertEqual(self._post(username=user.username).status_code, 200)
        self.assertEqual(self._post(username=user.username).status_code, 200)
        self.assertEqual(
            cache.get(admin_login_cache_key(IP))['n'], 2)

    @override_settings(
        ADMIN_LOGIN_MAX_FAILURES=99,
        ADMIN_LOGIN_WINDOW=60,
        ADMIN_LOGIN_DELAY_AFTER=2,
        ADMIN_LOGIN_DELAY_STEP=0.5,
        ADMIN_LOGIN_DELAY_MAX=3,
    )
    def test_progressive_delay_starts_after_threshold_and_is_capped(self):
        with mock.patch('pages.middleware.time.sleep') as sleep:
            for _ in range(8):
                self.assertEqual(self._post().status_code, 200)
        # Failures seen by attempts 3..8 are 2,3,4,5,6,7 ->
        # 0.5, 1.0, 1.5, 2.0, 2.5, then capped at 3.0.
        self.assertEqual(
            [call.args[0] for call in sleep.call_args_list],
            [0.5, 1.0, 1.5, 2.0, 2.5, 3.0],
        )

    @override_settings(**LOCK_AFTER_3)
    def test_language_prefixed_login_path_is_throttled_too(self):
        for _ in range(3):
            self._post(path='/fr/admin/login/')
        self.assertEqual(
            self._post(path='/fr/admin/login/').status_code, 429)

    @override_settings(**LOCK_AFTER_3)
    def test_csrf_rejection_is_not_counted_as_a_credential_failure(self):
        client = Client(enforce_csrf_checks=True)
        response = client.post(
            LOGIN_URL,
            {'username': 'ghost', 'password': 'wrong-password'},
            HTTP_HOST='localhost',
            REMOTE_ADDR=IP,
        )
        self.assertEqual(response.status_code, 403)
        self.assertIsNone(cache.get(admin_login_cache_key(IP)))

    @override_settings(ADMIN_LOGIN_THROTTLE_ENABLED=False, **LOCK_AFTER_3)
    def test_kill_switch_disables_the_throttle(self):
        for _ in range(3):
            self._post()
        self.assertEqual(self._post().status_code, 200)
        self.assertIsNone(cache.get(admin_login_cache_key(IP)))

    @override_settings(ADMIN_LOGIN_MAX_FAILURES=99, ADMIN_LOGIN_DELAY_AFTER=99)
    def test_error_message_does_not_reveal_whether_the_account_exists(self):
        user = get_user_model().objects.create_superuser(
            'realadmin', 'real@test.local', 'correct-horse-battery')
        known = self._post(username=user.username).content.decode('utf-8')
        unknown = self._post(
            username='no-such-account', ip='198.51.100.12').content.decode('utf-8')

        for body in (known, unknown):
            self.assertIn(
                'Please enter the correct username and password', body)
            self.assertNotIn('No such user', body)
            self.assertNotIn('does not exist', body)
        # Same rendered error block for both, so the page cannot be used to
        # probe which usernames are real.
        self.assertEqual(
            self._error_blocks(known), self._error_blocks(unknown))

    @staticmethod
    def _error_blocks(html):
        blocks = re.findall(r'<ul class="errorlist[^"]*">(.*?)</ul>', html, re.S)
        return [re.sub(r'<[^>]+>', '', b).strip() for b in blocks]
