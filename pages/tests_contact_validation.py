"""Contact form: server-rendered "why didn't it submit" feedback (2026-12-16).

A POST that skips the browser's native ``required`` checks (JavaScript off, a
scripted fill, or a direct POST) used to come back with an *empty*
``role="status" aria-live="polite"`` region: the visitor clicked submit and
nothing appeared to happen. The view now names the missing fields inside that
same status region, so the feedback is server-rendered and needs no JS.

Every assertion here is on rendered output (``response.content``) — not on
template or CSS source text (see ``tests_readtext_baseline``).
"""

import re

from django.core.cache import cache
from django.test import Client, TestCase, override_settings

BASE_HOST = 'localhost'
REQUIRED_PREFIX = 'Please fill in the required fields:'


def _post(path, data):
    # The rate limiter counts per IP + session in the cache; start each case
    # from a clean slate so the validation branch is the one under test.
    cache.clear()
    return Client().post(path, data, HTTP_HOST=BASE_HOST)


def _status_text(html):
    """Text inside the page's existing ``role="status"`` live region.

    The region sits directly above ``.contact-wrap``; the slice avoids matching
    form labels further down the page (which also contain "Name *" etc.).
    """
    start = html.index('role="status"')
    end = html.index('class="contact-wrap reveal"', start)
    text = re.sub(r'<[^>]+>', ' ', html[start:end])
    return ' '.join(text.split())


class ContactValidationFeedbackTests(TestCase):
    """Missing required fields must be visible, server-rendered and specific."""

    def test_empty_submission_names_every_missing_field(self):
        resp = _post('/contact/', {'name': '', 'email': '', 'message': ''})
        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode('utf-8')
        status = _status_text(html)
        self.assertIn(REQUIRED_PREFIX, status)
        for label in ('Name *', 'Email *', 'Message *'):
            self.assertIn(label, status,
                          '%r 没有出现在状态区：%r' % (label, status))
        # The GA4 contract is unchanged: still a validation failure, never a
        # success, and the event carries the enum only.
        self.assertIn("failure_type: 'validation'", html)
        self.assertNotIn('contact_submit_success', html)

    def test_summary_lists_only_the_fields_that_are_missing(self):
        resp = _post('/contact/', {
            'name': 'Jane Buyer',
            'email': 'jane@example.com',
            'message': '   ',
        })
        status = _status_text(resp.content.decode('utf-8'))
        self.assertIn('Message *', status)
        self.assertNotIn('Name *', status)
        self.assertNotIn('Email *', status)

    def test_feedback_renders_above_the_form(self):
        html = _post('/contact/', {}).content.decode('utf-8')
        # The status region comes before the form, so a visitor who just hit
        # submit sees it without scrolling back up.
        self.assertLess(
            html.index(REQUIRED_PREFIX),
            html.index('<form id="contactForm"'),
            '校验提示必须渲染在表单之前（状态区）',
        )

    def test_validation_message_is_translated_in_all_six_languages(self):
        cases = {
            'en': 'Please fill in the required fields: Name *, Email *, Message *.',
            'fr': 'Veuillez remplir les champs obligatoires suivants : '
                  'Nom *, E-mail *, Message *.',
            'es': 'Complete los siguientes campos obligatorios: '
                  'Nombre *, Correo *, Mensaje *.',
            'de': 'Bitte füllen Sie die folgenden Pflichtfelder aus: '
                  'Name *, E-Mail *, Nachricht *.',
            'ru': 'Пожалуйста, заполните следующие обязательные поля: '
                  'Имя *, Эл. почта *, Сообщение *.',
            'ar': 'يرجى ملء الحقول الإلزامية التالية: '
                  'الاسم *, البريد الإلكتروني *, الرسالة *.',
        }
        for lang, expected in cases.items():
            path = '/contact/' if lang == 'en' else '/%s/contact/' % lang
            status = _status_text(
                _post(path, {'name': '', 'email': '', 'message': ''})
                .content.decode('utf-8'))
            self.assertIn(expected, status, '%s 的提示没有译文：%r' % (lang, status))
            if lang != 'en':
                self.assertNotIn(REQUIRED_PREFIX, status,
                                 '%s 回退成了英文' % lang)

    @override_settings(CONTACT_RATE_LIMIT=0)
    def test_rate_limited_response_keeps_its_own_message(self):
        # Rate limiting is checked before validation: an empty POST over the
        # limit must still explain the throttle, not the missing fields.
        resp = _post('/contact/', {'name': '', 'email': '', 'message': ''})
        html = resp.content.decode('utf-8')
        status = _status_text(html)
        self.assertIn('Too many messages submitted recently', status)
        self.assertNotIn(REQUIRED_PREFIX, status)
        self.assertIn("failure_type: 'rate_limited'", html)

    def test_honeypot_still_pretends_success_without_events(self):
        resp = _post('/contact/', {
            'name': 'Bot',
            'email': 'bot@example.com',
            'message': 'spam',
            'company_website': 'https://spam.example',
        })
        html = resp.content.decode('utf-8')
        status = _status_text(html)
        self.assertIn('Your message has been sent successfully!', status)
        self.assertNotIn(REQUIRED_PREFIX, status)
        # The honeypot keeps emitting neither GA4 contact event.
        self.assertNotIn('contact_submit_failure', html)
        self.assertNotIn('contact_submit_success', html)
