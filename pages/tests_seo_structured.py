"""SEO/GEO batch 2026-12-14 (report items 8-11): structured data + OG tags.

Kept in its own module (not ``pages/tests.py``) because the seed pipeline was
being edited in parallel. Every guard here asserts a **rendered** value or a
parsed JSON-LD object, never a substring of the template source — a missing
meta tag parses fine, so only the value proves the tag fired.

Field honesty (explicit product decision): a date key is emitted only when the
data carries a real timestamp. Seed projects have no date field at all and seed
news rows have ``published_at`` but no ``updated_at``, so those keys are absent
from the production (seed) pages rather than guessed.
"""
import json
import re
from datetime import datetime
from urllib.parse import urlsplit

from django.conf import settings
from django.contrib.staticfiles import finders
from django.test import SimpleTestCase, TestCase, override_settings

LD_JSON_RE = re.compile(
    r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>', re.S)

ORIGIN = 'https://www.solaronelighting.com'


def _blocks(html):
    """Every JSON-LD block on the page, parsed. Raises on invalid JSON."""
    return [json.loads(body) for body in LD_JSON_RE.findall(html)]


def _block(html, schema_type):
    for block in _blocks(html):
        if block.get('@type') == schema_type:
            return block
    return None


def _meta(html, prop):
    found = re.search(
        r'<meta (?:property|name)="%s" content="([^"]*)"' % re.escape(prop),
        html)
    return found.group(1) if found else ''


def _metas(html, prop):
    return re.findall(
        r'<meta (?:property|name)="%s" content="([^"]*)"' % re.escape(prop),
        html)


def _seed():
    from pages.views.utils import _load_seed
    return _load_seed()


def _file_size(image_url):
    """Pixel size of the file an og:image URL points at, read independently."""
    from PIL import Image
    path = urlsplit(image_url).path
    if '/static/' not in path:
        return None
    found = finders.find(path.split('/static/', 1)[1])
    if not found:
        return None
    with Image.open(found) as image:
        return image.size


class LlmTxtStructureTests(SimpleTestCase):
    """Item 8: the AI summary must list every public entry point it means."""

    REQUIRED_PATHS = (
        '/stadium-lighting/',
        '/privacy/',
        '/terms/',
        '/news/feed.xml',
        '/llms.txt',
    )

    def _text(self):
        return (settings.BASE_DIR / 'llm.txt').read_text(encoding='utf-8')

    def test_site_structure_lists_all_public_entry_points(self):
        structure = self._text().split('## Site structure', 1)[1].split(
            '## ', 1)[0]
        for path in self.REQUIRED_PATHS:
            with self.subTest(path=path):
                self.assertIn(path, structure,
                              f'llm.txt Site structure 缺 {path}')

    def test_last_updated_is_a_real_iso_date(self):
        found = re.search(r'^# Last updated: (\d{4}-\d{2}-\d{2})$',
                          self._text(), re.M)
        self.assertIsNotNone(found, 'llm.txt 缺 "# Last updated: YYYY-MM-DD"')
        datetime.strptime(found.group(1), '%Y-%m-%d')

    def test_localized_entry_points_are_documented(self):
        """Every locale has pages and its own full-text llm.txt variant."""
        text = self._text()
        for prefix in ('/fr/', '/es/', '/de/', '/ru/', '/ar/'):
            self.assertIn(prefix, text, f'llm.txt 没有本地化入口 {prefix}')
        for variant in ('/llm.ar.txt', '/llm.fr.txt', '/llm.es.txt',
                        '/llm.de.txt', '/llm.ru.txt'):
            self.assertIn(variant, text, f'llm.txt 没有声明 {variant}')
        self.assertIn('canonical', text)


class NewsListingStructuredDataTests(TestCase):
    """Item 9a: /news/ declares CollectionPage + ItemList matching the grid."""

    ARTICLES = ('qa-news-seo-one', 'qa-news-seo-two')

    @classmethod
    def setUpTestData(cls):
        from pages.models import NewsArticle
        seed = _seed()['news'][0]
        for index, slug in enumerate(cls.ARTICLES):
            NewsArticle.objects.create(
                slug=slug,
                title=f'QA structured-data article {index + 1}.',
                summary='QA summary used by the structured-data guards.',
                content='QA body paragraph.',
                category=seed.get('category') or 'Company News',
                image=seed.get('image') or '',
                published_at=f'2026-0{index + 1}-01T00:00:00Z',
                is_published=True,
            )

    def _html(self, url='/news/'):
        resp = self.client.get(url, HTTP_HOST='localhost')
        self.assertEqual(200, resp.status_code)
        return resp.content.decode('utf-8')

    def test_every_jsonld_block_on_the_listing_parses(self):
        for block in _blocks(self._html()):
            self.assertEqual('https://schema.org', block.get('@context'))

    def test_listing_declares_collection_page(self):
        html = self._html()
        block = _block(html, 'CollectionPage')
        self.assertIsNotNone(block, '/news/ 缺 CollectionPage')
        self.assertEqual(f'{ORIGIN}/news/', block['url'])
        self.assertTrue(block['@id'].endswith('#collection'),
                        f'CollectionPage @id 不是片段：{block["@id"]!r}')
        self.assertEqual(f'{ORIGIN}/#website', block['isPartOf']['@id'])

    def test_item_list_mirrors_the_rendered_grid(self):
        html = self._html()
        item_list = _block(html, 'CollectionPage')['mainEntity']
        self.assertEqual('ItemList', item_list['@type'])
        items = item_list['itemListElement']
        # The two QA rows are the only news in the test DB.
        self.assertEqual(len(self.ARTICLES), len(items))
        self.assertEqual([1, 2], [item['position'] for item in items])
        for item in items:
            self.assertEqual('ListItem', item['@type'])
            self.assertEqual('WebPage', item['item']['@type'])
        # Same order as the cards actually rendered on the page.
        card_urls = [
            f'{ORIGIN}{href}' for href in re.findall(
                r'<a class="news-card[^"]*"\s+href="([^"]+)"', html)
        ]
        self.assertEqual(
            card_urls, [item['item']['url'] for item in items],
            'ItemList 顺序与页面卡片不一致')

    def test_collection_name_and_url_are_localized(self):
        html = self._html('/fr/news/')
        block = _block(html, 'CollectionPage')
        self.assertIsNotNone(block, '/fr/news/ 缺 CollectionPage')
        self.assertEqual(f'{ORIGIN}/fr/news/', block['url'])
        self.assertIn('SolarOne', block['name'])


class ContactPageStructuredDataTests(TestCase):
    """Item 9b: /contact/ declares ContactPage pointing at the Organization."""

    def _block_for(self, url):
        resp = self.client.get(url, HTTP_HOST='localhost')
        self.assertEqual(200, resp.status_code)
        html = resp.content.decode('utf-8')
        for block in _blocks(html):
            self.assertEqual('https://schema.org', block.get('@context'))
        block = _block(html, 'ContactPage')
        self.assertIsNotNone(block, f'{url} 缺 ContactPage')
        return block

    def test_contact_page_is_declared(self):
        block = self._block_for('/contact/')
        self.assertEqual(f'{ORIGIN}/contact/', block['url'])
        self.assertTrue(block['@id'].endswith('#contactpage'))
        self.assertEqual(f'{ORIGIN}/#organization', block['mainEntity']['@id'])
        self.assertEqual(f'{ORIGIN}/#organization', block['about']['@id'])

    def test_arabic_contact_page_is_declared_and_parsable(self):
        block = self._block_for('/ar/contact/')
        self.assertEqual(f'{ORIGIN}/ar/contact/', block['url'])
        self.assertIn('SolarOne', block['name'])


class NewsArticleStructuredDataTests(TestCase):
    """Item 10a: publisher logo inlined; dateModified only from a real field."""

    SLUG = 'qa-news-seo-detail'

    @classmethod
    def setUpTestData(cls):
        from django.utils.timezone import now
        from pages.models import NewsArticle
        seed = _seed()['news'][0]
        cls.article = NewsArticle.objects.create(
            slug=cls.SLUG,
            title='QA detail article.',
            summary='QA detail summary.',
            content='QA detail body.',
            category=seed.get('category') or 'Company News',
            image=seed.get('image') or '',
            published_at=now(),
            is_published=True,
        )

    def _html(self):
        resp = self.client.get(f'/news/{self.SLUG}/', HTTP_HOST='localhost')
        self.assertEqual(200, resp.status_code)
        return resp.content.decode('utf-8')

    def test_publisher_logo_is_the_same_image_as_the_organization(self):
        html = self._html()
        block = _block(html, 'NewsArticle')
        self.assertIsNotNone(block, 'news detail 缺 NewsArticle')
        org = _block(html, 'Organization')
        self.assertIsNotNone(org, 'base.html 的 Organization 块不见了')
        logo = block['publisher']['logo']
        self.assertEqual('ImageObject', logo['@type'])
        self.assertEqual(org['logo'], logo['url'],
                         'NewsArticle.publisher.logo 与 Organization.logo 不一致')

    def test_date_modified_comes_from_the_real_updated_at_column(self):
        block = _block(self._html(), 'NewsArticle')
        self.assertIn('dateModified', block,
                      'DB 行有 updated_at，dateModified 应输出')
        parsed = datetime.fromisoformat(block['dateModified'])
        self.assertIsNotNone(parsed)

    @override_settings(IS_VERCEL=True)
    def test_seed_path_omits_date_modified_instead_of_inventing_it(self):
        """Production reads the seed, which carries no edit timestamp."""
        slug = _seed()['news'][0]['slug']
        resp = self.client.get(f'/news/{slug}/', HTTP_HOST='localhost')
        self.assertEqual(200, resp.status_code)
        block = _block(resp.content.decode('utf-8'), 'NewsArticle')
        self.assertIsNotNone(block)
        self.assertIn('datePublished', block)
        self.assertNotIn('dateModified', block,
                         'seed 行没有 updated_at，不能拿 published_at 冒充修改日期')


class ProjectArticleStructuredDataTests(TestCase):
    """Item 10b: project dates stay absent while the data carries none."""

    def _article(self, url):
        resp = self.client.get(url, HTTP_HOST='localhost')
        self.assertEqual(200, resp.status_code)
        return _block(resp.content.decode('utf-8'), 'Article')

    def test_project_article_has_no_fabricated_dates(self):
        slug = _seed()['projects'][0]['slug']
        block = self._article(f'/projects/{slug}/')
        self.assertIsNotNone(block, 'project detail 缺 Article')
        for key in ('datePublished', 'dateModified'):
            self.assertNotIn(
                key, block,
                f'seed 项目没有日期字段，{key} 不应出现（不得编造）')

    def test_project_pages_still_carry_author(self):
        slug = _seed()['projects'][0]['slug']
        block = self._article(f'/projects/{slug}/')
        self.assertEqual('Organization', block['author']['@type'])


class OpenGraphCompletenessTests(TestCase):
    """Item 11: locale form, alternates, image alt, image size, no fake handle."""

    def _html(self, url):
        resp = self.client.get(url, HTTP_HOST='localhost')
        self.assertEqual(200, resp.status_code)
        return resp.content.decode('utf-8')

    def test_og_locale_uses_language_territory(self):
        expected = {
            '/': 'en_US',
            '/fr/': 'fr_FR',
            '/es/': 'es_ES',
            '/de/': 'de_DE',
            '/ru/': 'ru_RU',
            '/ar/': 'ar_AR',
        }
        for url, locale in expected.items():
            with self.subTest(url=url):
                value = _meta(self._html(url), 'og:locale')
                self.assertEqual(locale, value,
                                 f'{url} og:locale 应为 {locale}，实际 {value!r}')
                self.assertRegex(value, r'^[a-z]{2}_[A-Z]{2}$')

    def test_og_locale_alternates_cover_every_other_locale(self):
        html = self._html('/fr/')
        alternates = _metas(html, 'og:locale:alternate')
        self.assertEqual(5, len(alternates), f'alternate 数量不对：{alternates}')
        self.assertNotIn('fr_FR', alternates, '不能把自己列为 alternate')
        for locale in ('en_US', 'es_ES', 'de_DE', 'ru_RU', 'ar_AR'):
            self.assertIn(locale, alternates)

    def test_og_image_has_alt_text(self):
        for url in ('/', '/fr/', '/news/', '/contact/'):
            with self.subTest(url=url):
                self.assertTrue(_meta(self._html(url), 'og:image:alt'),
                                f'{url} 缺 og:image:alt')

    def test_default_card_advertises_its_real_pixel_size(self):
        html = self._html('/')
        self.assertEqual(
            (1200, 630),
            (int(_meta(html, 'og:image:width')),
             int(_meta(html, 'og:image:height'))),
            'og:image:width/height 与提交的 1200x630 卡片不一致')

    def test_page_specific_image_size_matches_the_file(self):
        slug = _seed()['projects'][0]['slug']
        html = self._html(f'/projects/{slug}/')
        size = _file_size(_meta(html, 'og:image'))
        self.assertIsNotNone(size, 'og:image 指向的文件在 static 下找不到')
        self.assertEqual(
            size,
            (int(_meta(html, 'og:image:width')),
             int(_meta(html, 'og:image:height'))),
            'og:image:width/height 与该页实际图片文件尺寸不一致')

    def test_size_tags_come_from_the_build_table_when_disk_is_absent(self):
        """Production-only gap (2026-12-14): Vercel excludes ``static/**``.

        ``vercel.json`` keeps the source images out of the serverless bundle, so
        the build-time ``IMAGE_SIZES`` map is the only thing that can answer
        there. Simulate that environment: the disk fallback returns nothing and
        the bundled table answers with a size that is deliberately *different*
        from the real file. Only a tag that actually consults the table can emit
        1111x777 — the previous disk-only implementation shipped no tags at all,
        which is exactly the failure this guard exists to catch.
        """
        from unittest import mock

        from pages import image_variants

        table = {'images/og-default.webp': (1111, 777)}
        image_variants._size_cache.clear()
        try:
            with mock.patch.object(image_variants, '_bundled_image_sizes',
                                   return_value=table), \
                    mock.patch.object(image_variants, '_disk_image_size',
                                      return_value=None):
                html = self._html('/')
        finally:
            image_variants._size_cache.clear()

        self.assertEqual('1111', _meta(html, 'og:image:width'),
                         'og:image:width 没有从构建期尺寸表取值')
        self.assertEqual('777', _meta(html, 'og:image:height'),
                         'og:image:height 没有从构建期尺寸表取值')

        # Cache isolation: with the patches gone the real card size is back.
        self.assertEqual('1200', _meta(self._html('/'), 'og:image:width'))
        self.assertEqual('630', _meta(self._html('/'), 'og:image:height'))

    def test_no_twitter_site_without_a_real_handle(self):
        """SiteConfig has no X/Twitter field, so any @handle would be invented."""
        from pages.models import SiteConfig
        fields = {f.name for f in SiteConfig._meta.get_fields()}
        if any('twitter' in name or name == 'x_handle' for name in fields):
            self.skipTest('SiteConfig now stores a handle; emit twitter:site')
        for url in ('/', '/contact/'):
            with self.subTest(url=url):
                self.assertNotIn('<meta name="twitter:site"',
                                 self._html(url),
                                 '没有真实 X handle，不应输出 twitter:site')

    def test_canonical_and_hreflang_are_untouched(self):
        html = self._html('/fr/news/')
        self.assertEqual(
            1, len(re.findall(r'<link rel="canonical"', html)),
            'canonical 数量变了')
        self.assertEqual(
            7, len(re.findall(r'<link rel="alternate" hreflang=', html)),
            'hreflang 应为 6 语种 + x-default')
        self.assertIn(f'<link rel="canonical" href="{ORIGIN}/fr/news/">', html)


class JsonLdParsesEverywhereTests(TestCase):
    """All structured data on the public pages must be valid JSON."""

    PATHS = (
        '/', '/products/', '/projects/', '/news/', '/contact/',
        '/about/', '/stadium-lighting/', '/privacy/', '/terms/',
        '/fr/', '/ar/contact/',
    )

    def test_every_block_parses(self):
        for url in self.PATHS:
            with self.subTest(url=url):
                resp = self.client.get(url, HTTP_HOST='localhost')
                self.assertEqual(200, resp.status_code)
                blocks = _blocks(resp.content.decode('utf-8'))
                self.assertTrue(blocks, f'{url} 没有任何 JSON-LD')
                for block in blocks:
                    self.assertEqual('https://schema.org', block.get('@context'))
