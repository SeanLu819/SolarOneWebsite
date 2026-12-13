"""Guard: SEO batch B1 — robots.txt allows the expanded AI crawler set.

RFC 9309: a crawler obeys only the most specific matching group, so a named
group does NOT inherit `Disallow: /admin/` from `*`. Every named AI group must
repeat that rule, otherwise allowing the bot silently opens the Django admin.
"""
from django.test import TestCase

# The 10 crawlers added in B1, on top of the 6 already present.
NEW_AI_CRAWLERS = [
    'meta-externalagent',
    'CCBot',
    'Bytespider',
    'Amazonbot',
    'Claude-User',
    'ChatGPT-User',
    'DuckAssistBot',
    'YouBot',
    'Omgilibot',
    'Diffbot',
]

EXISTING_AI_CRAWLERS = [
    'GPTBot', 'OAI-SearchBot', 'ClaudeBot',
    'PerplexityBot', 'Google-Extended', 'Applebot-Extended',
]

#: Paths denied to `*` that must be denied to every named AI bot as well.
SENSITIVE_PATHS = ['/admin/']


class RobotsAiCrawlerTests(TestCase):
    def _body(self):
        resp = self.client.get('/robots.txt')
        self.assertEqual(resp.status_code, 200)
        return resp, resp.content.decode('utf-8')

    def test_robots_txt_declares_utf8_charset(self):
        resp, _ = self._body()
        self.assertIn('charset=utf-8', resp['Content-Type'].lower(),
                      'robots.txt contains non-ASCII comments; without a '
                      'charset crawlers may see mojibake')

    def test_all_new_ai_crawlers_are_allowed(self):
        _, body = self._body()
        for agent in NEW_AI_CRAWLERS:
            self.assertIn(
                'User-agent: %s' % agent, body,
                'robots.txt must allow the %s AI crawler' % agent)
            # each allowed block must grant full access
            self.assertIn('User-agent: %s\nAllow: /' % agent, body,
                          '%s lost its Allow: / line' % agent)

    def test_named_ai_groups_still_deny_sensitive_paths(self):
        """A named group overrides `*`, so it must repeat the admin deny."""
        _, body = self._body()
        for agent in NEW_AI_CRAWLERS + EXISTING_AI_CRAWLERS:
            for path in SENSITIVE_PATHS:
                self.assertIn(
                    'User-agent: %s\nAllow: /\nDisallow: %s' % (agent, path),
                    body,
                    'named group %s no longer denies %s (RFC 9309: it does '
                    'not inherit the * group)' % (agent, path))

    def test_existing_ai_crawlers_still_present(self):
        _, body = self._body()
        for agent in EXISTING_AI_CRAWLERS:
            self.assertIn('User-agent: %s' % agent, body)
