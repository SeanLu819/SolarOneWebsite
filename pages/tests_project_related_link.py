"""Guard: project detail pages inject a keyword-rich internal anchor link to the
project landing pages, mapped from the project's sport_type.

Non-sports venues (AIRPORT / ROADWAY / INFRASTRUCTURE) must NOT show the block.
The block is rendered by templates/project_detail.html and driven by the
SPORT_TYPE_TO_LANDING map in pages/views/views_projects.py.

v1.10.0: football and tennis point at /projects/football/ and
/projects/tennis/ (real project collections) instead of the retired keyword
landing pages.
2026-12-15: every other sport points at /stadium-lighting/, not /products/. The
catalogue index is not a keyword page, so baseball / ski / velodrome / ice-arena
detail pages were voting for nothing; the hub is where those venues are
consolidated (docs/venue-aggregation-decision-2026-12-15.md §3).

This module also guards the two entry points that gave the same pages a way in
from a page a crawler actually visits:
  * /projects/ → /stadium-lighting/ handoff (templates/projects.html);
  * the hub's secondary links to /projects/football/ and /projects/tennis/
    (templates/stadium_lighting.html, ``SPORT_COLLECTION_LINKS``).
"""
import re

from django.test import TestCase

from pages.views.views_projects import SPORT_TYPE_TO_LANDING


class ProjectRelatedLinkTests(TestCase):
    def _get(self, slug, extra=None):
        headers = {'HTTP_HOST': 'localhost'}
        if extra:
            headers.update(extra)
        return self.client.get('/projects/%s/' % slug, **headers)

    @staticmethod
    def _solution_links(html):
        """The related-solutions anchor list only, so nav/footer never satisfy
        an assertion about *this* block."""
        match = re.search(
            r'<div class="related-solutions-links">(.*?)</div>', html, re.S)
        return match.group(1) if match else ''

    def test_football_project_links_to_football_collection(self):
        resp = self._get('football-field-led-retrofit')
        self.assertEqual(resp.status_code, 200)
        content = resp.content.decode()
        self.assertIn('Related Lighting Solutions', content)
        self.assertIn('href="/projects/football/"', content)
        self.assertIn('Football Stadium Lights', content)

    def test_tennis_project_links_to_tennis_collection(self):
        resp = self._get('morgan-state-university-tennis-courts')
        self.assertEqual(resp.status_code, 200)
        content = resp.content.decode()
        self.assertIn('href="/projects/tennis/"', content)
        self.assertIn('Tennis Court Lighting', content)

    def test_baseball_project_links_to_the_stadium_hub(self):
        # 2026-12-15: was /products/ (the catalogue) — the hub is the page that
        # actually sells these venues.
        resp = self._get('baseball-field-led-retrofit')
        self.assertEqual(resp.status_code, 200)
        content = resp.content.decode()
        links = self._solution_links(content)
        self.assertIn('href="/stadium-lighting/"', links)
        self.assertIn('LED Stadium Lights', links)
        self.assertNotIn('href="/products/"', links)

    def test_ski_and_velodrome_projects_link_to_the_stadium_hub(self):
        for slug in ('nanshan-ski-village', 'chunan-velodrome'):
            resp = self._get(slug)
            self.assertEqual(resp.status_code, 200, slug)
            links = self._solution_links(resp.content.decode())
            self.assertIn('href="/stadium-lighting/"', links, slug)
            self.assertNotIn('href="/products/"', links, slug)

    def test_every_sport_maps_to_one_of_the_three_landing_pages(self):
        # Contract on the map itself: no sport may fall back to the catalogue.
        self.assertEqual(
            set(SPORT_TYPE_TO_LANDING.values()),
            {'football', 'tennis', 'stadium'})
        self.assertEqual(SPORT_TYPE_TO_LANDING['BASEBALL_FIELD'], 'stadium')
        self.assertEqual(SPORT_TYPE_TO_LANDING['SKI_AREA'], 'stadium')
        self.assertEqual(SPORT_TYPE_TO_LANDING['VELODROME'], 'stadium')

    def test_non_sports_project_has_no_related_link(self):
        # AIRPORT / INFRASTRUCTURE must not inject an irrelevant product link.
        # The CSS class names exist on every page (inline <style>), so we assert
        # on the rendered block LABEL text and the anchor hrefs, not the class.
        resp = self._get('beijing-capital-international-airport')
        self.assertEqual(resp.status_code, 200)
        content = resp.content.decode()
        self.assertNotIn('Related Lighting Solutions', content)
        self.assertNotIn('/projects/football/', content)
        self.assertNotIn('/projects/tennis/', content)
        self.assertNotIn('/products/sports-lighting/', content)
        self.assertEqual(self._solution_links(content), '')

    def test_french_project_renders_translated_anchor(self):
        # French is served via the /fr/ URL prefix (matches production hreflang).
        resp = self.client.get('/fr/projects/football-field-led-retrofit/',
                               HTTP_HOST='localhost')
        self.assertEqual(resp.status_code, 200)
        content = resp.content.decode()
        # French catalog entry for the football anchor phrase.
        self.assertIn('Projecteurs de stade de football', content)
        self.assertNotIn('>Football Stadium Lights<', content)

    def test_related_link_is_a_real_anchor_not_plain_text(self):
        resp = self._get('football-field-led-retrofit')
        content = resp.content.decode()
        # The anchor must wrap the keyword phrase in an <a> tag.
        self.assertTrue(
            re.search(r'<a[^>]*href="/projects/football/"[^>]*>'
                      r'[^<]*Football Stadium Lights[^<]*</a>', content),
            'related link is not a proper anchor around the keyword phrase')
        # The rendered block label must be present (proves the block rendered).
        self.assertIn('Related Lighting Solutions', content)


class ProjectsIndexStadiumHandoffTests(TestCase):
    """The sport-filtered listing hands venue visitors to the hub (2026-12-15).

    The paragraph was gated on ``collection_key``, a variable no view ever
    passed, so it never rendered on any URL — measured 2026-12-15 as zero
    contextual links from /projects/ to /stadium-lighting/. The gate stays (the
    general index is covered by tests_seo_p4.StadiumPageTests) and is now fed
    from the active sport filter.
    """

    @staticmethod
    def _handoff(html):
        match = re.search(
            r'<p class="projects-stadium-handoff">(.*?)</p>', html, re.S)
        return match.group(1) if match else ''

    def test_sport_filtered_listing_hands_off_to_the_hub(self):
        resp = self.client.get(
            '/projects/?venue=OUTDOOR&sport=BASEBALL_FIELD',
            HTTP_HOST='localhost')
        self.assertEqual(resp.status_code, 200)
        handoff = self._handoff(resp.content.decode())
        self.assertTrue(handoff, 'the sport-filtered listing did not render the '
                                 '/stadium-lighting/ handoff')
        self.assertIn('href="/stadium-lighting/"', handoff)
        self.assertIn('Which luminaire do these venues use?', handoff)

    def test_general_index_stays_without_the_handoff(self):
        # Same contract as tests_seo_p4; duplicated here so a future edit to
        # either side sees both expectations.
        resp = self.client.get('/projects/', HTTP_HOST='localhost')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(self._handoff(resp.content.decode()), '')

    def test_filter_links_stay_nofollow(self):
        # The sidebar facet links are deliberately nofollow; rendering the
        # hand-off must not have made them followable.
        resp = self.client.get('/projects/', HTTP_HOST='localhost')
        content = resp.content.decode()
        child = re.search(
            r'<a href="[^"]*sport=[^"]*"[^>]*class="sidebar-nav-child[^"]*">',
            content)
        self.assertIsNotNone(child, 'sidebar facet link not found')
        self.assertIn('rel="nofollow"', child.group(0))


class StadiumHubSecondaryEntryTests(TestCase):
    """The hub is the entry point for the two sport collections (2026-12-15).

    /projects/football/ and /projects/tennis/ had five inbound links each, all
    from their own project detail pages, and no nav/footer slot. The hub carries
    the secondary entry instead of the primary nav.
    """

    def _get(self, path):
        return self.client.get(path, HTTP_HOST='localhost')

    @staticmethod
    def _all_projects_paragraph(html):
        match = re.search(
            r'<p class="stadium-all-projects">(.*?)</p>', html, re.S)
        return match.group(1) if match else ''

    def test_hub_links_to_both_sport_collections(self):
        resp = self._get('/stadium-lighting/')
        self.assertEqual(resp.status_code, 200)
        content = resp.content.decode()
        block = self._all_projects_paragraph(content)
        self.assertIn('href="/projects/football/"', block)
        self.assertIn('href="/projects/tennis/"', block)
        self.assertIn('Football Stadium Lights', block)
        self.assertIn('Tennis Court Lighting', block)

    def test_hub_labels_are_localised(self):
        content = self._get('/fr/stadium-lighting/').content.decode()
        block = self._all_projects_paragraph(content)
        self.assertIn('/fr/projects/football/', block)
        self.assertIn('/fr/projects/tennis/', block)
        self.assertIn('Projecteurs de stade de football', block)

    def test_sport_landings_do_not_link_to_themselves(self):
        for path, own in (('/projects/football/', '/projects/football/'),
                          ('/projects/tennis/', '/projects/tennis/')):
            resp = self._get(path)
            self.assertEqual(resp.status_code, 200)
            self.assertNotIn('sport_collection_links', resp.context, path)
            block = self._all_projects_paragraph(resp.content.decode())
            self.assertIn('href="/projects/"', block, path)
            self.assertNotIn(own, block, path)
