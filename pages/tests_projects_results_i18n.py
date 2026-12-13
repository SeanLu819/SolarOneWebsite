"""Guard: a project results text that exists in English must be localized.

P1 收口（2026-12-13）：``/fr|es|de|ru|ar/projects/<slug>/`` 曾在 Morgan State
与 Nanshan 两个项目上直接渲染英文 Results 段落 —— hreflang 声明了 5 个语种，
正文却回退英文。策略定死为：

* 英文 results 非空 → 五个语种都必须有译文（数据层守卫）；
* 英文 results 为空 → 页面不渲染 Results 区块，不存在「英文回退」问题。

渲染层再守一遍：本地化详情页不得出现英文 results 原文。
"""
import html
import json
import re
from pathlib import Path

from django.conf import settings
from django.test import TestCase

LANGS = ('fr', 'es', 'de', 'ru', 'ar')


def _text(value):
    """Tags + entities + whitespace normalised -- ``nl2para`` splits on newlines."""
    value = re.sub(r'<[^>]+>', ' ', value)
    value = html.unescape(value)
    return re.sub(r'\s+', ' ', value).strip()


def _seed():
    path = Path(settings.BASE_DIR) / 'seed_data.json'
    return json.loads(path.read_text(encoding='utf-8'))


class ProjectResultsTranslationTests(TestCase):
    def test_every_non_empty_english_results_has_five_locales(self):
        for project in _seed()['projects']:
            english = (project.get('results') or '').strip()
            if not english:
                continue
            translations = project.get('translations') or {}
            for lang in LANGS:
                self.assertTrue(
                    ((translations.get(lang) or {}).get('results') or '').strip(),
                    '%s: %s results missing (English text would leak on /%s/)'
                    % (project['slug'], lang, lang))

    def test_localized_pages_never_render_the_english_results(self):
        for project in _seed()['projects']:
            english = (project.get('results') or '').strip()
            localized = (((project.get('translations') or {}).get('fr') or {})
                         .get('results') or '').strip()
            if not english or not localized:
                continue
            response = self.client.get(
                '/fr/projects/%s/' % project['slug'], HTTP_HOST='localhost')
            self.assertEqual(response.status_code, 200)
            body = _text(response.content.decode('utf-8'))
            self.assertIn(_text(localized), body,
                          '%s: French results did not render' % project['slug'])
            self.assertNotIn(_text(english), body,
                             '%s: English results leaked into the French page'
                             % project['slug'])
