"""`/about/` 的「下单前该核什么」区块（2026-12-17，第一波 #4）。

`LED stadium lighting manufacturer` 这个词几乎没有搜索量，它的用处不在流量：
第一次接触的采购拿它判断「这是不是真厂」。所以 `/about/` 尾部新增一个 H2
区块，只放**站内已有、可核**的事实（2007 年起制造、USCC 与顺义厂址、
500+ 项目 / 50+ 国家、19 个型号的 −40~55 °C + IP66 + 10 kV、DIALux 与结构
设计随方案交付），结尾落到 `/contact/` 与 `/projects/`。

本模块钉住四件事：

1. 每条事实都真的出现在渲染结果里，且数字与 `seed_data.json` 一致 —— 文案
   改数字而数据源没改，会在这里变红（不许自编数字）；
2. 认证严格不写：`llm.txt` 已声明没有 SASO / G-Mark，FIFA 也不是本站资质，
   区块里出现任何一个都算违约；
3. 结尾两个转化落点指向 `/contact/` 与 `/projects/`；
4. 六语齐发：五个非英语语种的 H2 必须是译文（不是英文回退），链接带本地化
   前缀。gettext 表的完整覆盖由 `I18nCatalogGuardTests` 负责，这里只钉本区
   块的可见结果。

全部断言打在渲染 HTML 上，不读模板源码（理由同 `tests_readtext_baseline`）。
"""
import html as html_lib
import io
import json
import re
from pathlib import Path

from django.conf import settings
from django.test import TestCase
from django.urls import reverse

SECTION_RE = re.compile(
    r'<section[^>]*\bid="before-you-order"[^>]*>(.*?)</section>', re.S)
H2_RE = re.compile(r'<h2[^>]*>(.*?)</h2>', re.S)

H2_EN = 'What to Check Before You Order'

H2_TRANSLATED = {
    'fr': "Ce qu'il faut vérifier avant de commander",
    'es': 'Qué comprobar antes de hacer el pedido',
    'de': 'Was Sie vor der Bestellung prüfen sollten',
    'ru': 'Что проверить перед заказом',
    'ar': 'ما ينبغي التحقق منه قبل الطلب',
}

#: 五个可核事实的锚点，逐项对应要求里的清单。
FACT_ANCHORS = (
    '2007',
    'USCC 91110116663729775X',
    'No. 7 Jinyi Street',
    'Shunyi District',
    '500+ delivered projects',
    '50+ countries',
    '19 luminaire models',
    '-40 °C to 55 °C',
    'IP66',
    '10 kV',
    'DIALux',
)

#: 站内没有的认证/资质，一个字都不许出现（见 llm.txt 的声明）。
FORBIDDEN_CLAIMS = ('FIFA', 'SASO', 'G-Mark', 'G Mark', 'certificate No')


class AboutOrderChecklistTests(TestCase):
    def _html(self, path='/about/'):
        resp = self.client.get(path, HTTP_HOST='localhost')
        self.assertEqual(200, resp.status_code, path)
        return html_lib.unescape(resp.content.decode('utf-8'))

    def _section(self, path='/about/'):
        page = self._html(path)
        match = SECTION_RE.search(page)
        self.assertIsNotNone(
            match, '/about/ 没有渲染 id="before-you-order" 区块')
        return page, match.group(1)

    @staticmethod
    def _seed():
        """内容真源 seed_data.json（生产构建用的就是它），不是模板源码。"""
        with io.open(Path(settings.BASE_DIR, 'seed_data.json'),
                     encoding='utf-8') as fh:
            return json.load(fh)

    def test_section_is_a_real_h2_block_of_five_points(self):
        _, section = self._section()
        h2 = H2_RE.search(section)
        self.assertIsNotNone(h2, '新区块里没有 H2')
        self.assertEqual(H2_EN, h2.group(1).strip())
        self.assertEqual(
            5, section.count('class="about-service-card'),
            '五个可核事实应各占一张卡片（卡片数变了说明内容被删/被加）')
        for num in ('01', '02', '03', '04', '05'):
            self.assertIn('>%s</div>' % num, section,
                          '编号 %s 不见了' % num)

    def test_every_point_is_a_fact_already_published_on_the_site(self):
        _, section = self._section()
        for anchor in FACT_ANCHORS:
            self.assertIn(
                anchor, section,
                '可核事实锚点缺失：%r（不要改成自编数字/说法）' % anchor)

    def test_no_certification_the_site_does_not_hold(self):
        page, section = self._section()
        for claim in FORBIDDEN_CLAIMS:
            self.assertNotIn(
                claim, section,
                '区块里出现了站内没有的认证/资质：%r' % claim)
        # 反向自检：整页同样不该出现（页脚等位置也没有这些标记）。
        for claim in ('FIFA', 'SASO', 'G-Mark'):
            self.assertNotIn(claim, page,
                             '/about/ 全页出现了站内没有的认证：%r' % claim)

    def test_inquiry_links_land_on_contact_and_projects(self):
        _, section = self._section()
        self.assertIn('href="%s"' % reverse('contact'), section)
        self.assertIn('href="%s"' % reverse('projects'), section)

    def test_section_sits_after_services_and_before_the_closing_cta(self):
        page = self._html()
        self.assertLess(
            page.index('id="before-you-order"'),
            page.index('about-band--cta'),
            '新区块应该在收尾 CTA 之前（它自己就是转化落点）')
        self.assertGreater(
            page.index('id="before-you-order"'),
            page.index('Lighting Projects Made Simple'),
            '新区块应该排在 Services 之后')

    def test_nineteen_models_matches_the_published_rating_set(self):
        """「19 个型号」不是文案数字，而是 seed 里带齐三项评级的型号数。"""
        seed = self._seed()
        rated = [
            p for p in seed['products']
            if self._has_full_rating(p)
        ]
        _, section = self._section()
        match = re.search(r'(\d+) luminaire models', section)
        self.assertIsNotNone(match, '文案里的型号数不见了')
        self.assertEqual(
            int(match.group(1)), len(rated),
            '文案写的型号数与 seed_data.json 里带齐评级（−40~55 °C / IP66 / '
            '10 kV）的产品数不一致')
        self.assertEqual(19, len(rated), '带齐评级的产品数变了（原为 19）')

    @staticmethod
    def _has_full_rating(product):
        data = {
            str(row.get('label')): str(row.get('value'))
            for row in product.get('energy_data') or []
        }
        return (
            data.get('Operating Temperature Range') == '-40°C to 55°C'
            and data.get('IP Rating') == 'IP66'
            and data.get('Surge (Common Mode / Differential Mode)') == '10kV'
        )

    def test_project_and_country_counts_match_the_site_config(self):
        cfg = self._seed()['siteconfig']
        _, section = self._section()
        self.assertIn(cfg['about_stat_projects'], section,
                      '项目数应与 SiteConfig 的 about_stat_projects 同一口径')
        self.assertIn(cfg['about_stat_countries'], section,
                      '国家数应与 SiteConfig 的 about_stat_countries 同一口径')

    def test_h2_is_translated_in_every_locale(self):
        for lang, expected in H2_TRANSLATED.items():
            with self.subTest(lang=lang):
                _, section = self._section('/%s/about/' % lang)
                h2 = H2_RE.search(section)
                self.assertIsNotNone(h2, '%s 的区块没有 H2' % lang)
                self.assertEqual(
                    expected, h2.group(1).strip(),
                    '%s 的 H2 未按约定翻译' % lang)
                self.assertNotIn(
                    H2_EN, section, '%s 泄漏了英文 H2（翻译缺失）' % lang)

    def test_closing_links_keep_the_locale_prefix(self):
        for lang in H2_TRANSLATED:
            with self.subTest(lang=lang):
                _, section = self._section('/%s/about/' % lang)
                self.assertIn('href="/%s/contact/"' % lang, section)
                self.assertIn('href="/%s/projects/"' % lang, section)
