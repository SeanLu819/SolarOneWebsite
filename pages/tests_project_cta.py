"""Conversion-path guards for the project detail page (2026-12-16).

Audited before the change: ``templates/project_detail.html`` had **no** inquiry
path of its own. Every ``/contact/`` anchor in the render came from global
chrome — and the desktop "Contact Us" (``.nav-actions``) is ``display:none`` at
``<=1024px``, so a phone visitor had the drawer and the footer only. The page's
own calls to action were a PDF download, an external video link, the sport
collection/hub anchor and the hand-picked luminaires: none of them asks for the
enquiry the page exists to earn.

Two placements, one link shape:

* under the hero lead — above the fold at 390 / 768 / 1024 / 1280 (measured);
* at the end of the evidence chain — the luminaires used on this site were
  moved up from page end so the order reads proof (Results) -> same product
  (Related Products) -> quote, instead of proof -> FAQ -> PDF -> hub -> product.

The link reuses the prefill machinery ``views_contact`` already had
(``product`` / ``product_name``) plus ``ref=project``, so the visitor lands on a
form that names the venue instead of a blank one.

Everything here asserts rendered output, never template source — see
``tests_readtext_baseline`` (the source-text baseline is frozen at 145).
"""
import re
from urllib.parse import parse_qs, urlparse

from django.test import TestCase

#: A sport venue with results, a PDF and a hand-picked luminaire.
SPORT_PROJECT = 'football-field-led-retrofit'
#: A non-sport venue: no ``related_landing``, so it has no collection/hub anchor
#: — the CTA must not depend on that block existing.
NON_SPORT_PROJECT = 'beijing-capital-international-airport'
#: No ``results`` and no ``pdf_url``: the CTA must not be gated on either.
BARE_PROJECT = 'narbonne-arena'

CTA_BLOCK_RE = re.compile(r'<div class="project-cta[^"]*">(.*?)</div>', re.S)


class ProjectQuoteCtaTests(TestCase):
    """The page must carry a quote CTA, on every project, as a real link."""

    def _html(self, slug):
        resp = self.client.get('/projects/%s/' % slug, HTTP_HOST='localhost')
        self.assertEqual(resp.status_code, 200, slug)
        return resp.content.decode()

    def _blocks(self, slug):
        return CTA_BLOCK_RE.findall(self._html(slug))

    def test_every_project_renders_the_quote_cta_twice(self):
        """Two placements, pinned: hero + end of the evidence chain.

        A third or fourth copy would be noise; one would lose either the first
        screen or the end of the proof. Counting is the cheapest way to keep
        both without asserting where in the file they were written.
        """
        for slug in (SPORT_PROJECT, NON_SPORT_PROJECT, BARE_PROJECT):
            with self.subTest(slug=slug):
                self.assertEqual(
                    2, len(self._blocks(slug)),
                    '%s: expected the hero CTA and the end-of-chain CTA' % slug)

    def test_the_cta_is_an_anchor_not_a_button(self):
        """It navigates to /contact/; a <button> would need JS to do that."""
        for slug in (SPORT_PROJECT, NON_SPORT_PROJECT):
            for block in self._blocks(slug):
                with self.subTest(slug=slug):
                    self.assertRegex(
                        block, r'<a [^>]*class="btn-primary"',
                        'the CTA is not an <a class="btn-primary">')
                    self.assertNotIn('<button', block,
                                     'a button with an href is not a link')
                    self.assertIn('Get a Quote for a Similar Project', block)

    def test_the_link_carries_the_project_into_the_contact_form(self):
        blocks = self._blocks(SPORT_PROJECT)
        href = re.search(r'href="([^"]+)"', blocks[0]).group(1)
        query = parse_qs(urlparse(href).query)
        self.assertEqual([SPORT_PROJECT], query.get('product'))
        self.assertEqual(['project'], query.get('ref'))
        # product_name is the human-readable venue: the form shows this text.
        self.assertTrue(query.get('product_name'),
                        'the CTA drops the project name — the form would only '
                        'carry a slug')

    def test_both_placements_point_at_the_same_target(self):
        hrefs = {
            re.search(r'href="([^"]+)"', block).group(1)
            for block in self._blocks(SPORT_PROJECT)
        }
        self.assertEqual(1, len(hrefs),
                         'the two CTA placements disagree: %s' % hrefs)


class ProjectEvidenceChainOrderTests(TestCase):
    """proof -> same product -> quote, in that order, in the rendered page."""

    PAGE = '/projects/%s/' % SPORT_PROJECT

    def test_luminaires_and_cta_follow_the_results_and_precede_the_faq(self):
        html = self.client.get(self.PAGE, HTTP_HOST='localhost').content.decode()
        results = html.find('detail-results-label')
        products = html.find('class="related-products"')
        end_cta = html.find('project-cta--end')
        faq = html.find('project-faq')
        for name, pos in (('results', results), ('related products', products),
                          ('end CTA', end_cta), ('FAQ', faq)):
            self.assertGreater(pos, -1, '%s did not render' % name)
        self.assertLess(results, products,
                        'Related Products must follow the measured results')
        self.assertLess(products, end_cta,
                        'the quote CTA must come after the luminaires it follows')
        self.assertLess(end_cta, faq,
                        'the CTA is buried behind the FAQ again')


class ProjectCtaContactRoundTripTests(TestCase):
    """Following the CTA must land on a form that already names the venue."""

    def _href(self, slug):
        html = self.client.get('/projects/%s/' % slug,
                               HTTP_HOST='localhost').content.decode()
        block = CTA_BLOCK_RE.findall(html)[0]
        return re.search(r'href="([^"]+)"', block).group(1)

    def test_the_contact_page_shows_the_project_not_a_blank_form(self):
        href = self._href(SPORT_PROJECT)
        resp = self.client.get(href, HTTP_HOST='localhost')
        self.assertEqual(resp.status_code, 200, href)
        html = resp.content.decode()
        self.assertIn('Project of Interest', html,
                      'the prefilled field is still labelled "Product of '
                      'Interest" for a project enquiry')
        query = parse_qs(urlparse(href).query)
        venue = query['product_name'][0]
        # Rendered twice: the hidden field that posts it, the readonly display.
        self.assertIn('name="product_name" value="%s"' % venue, html)
        self.assertIn('id="formProduct" value="%s"' % venue, html)

    def test_the_sample_request_keeps_its_own_label(self):
        """ref=sample is the product page's flow; it must not be relabelled."""
        resp = self.client.get(
            '/contact/?product=fl6m&product_name=FL6M&ref=sample',
            HTTP_HOST='localhost')
        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode()
        self.assertIn('Product of Interest', html)
        self.assertNotIn('Project of Interest', html)

    def test_a_plain_contact_visit_shows_neither_prefilled_label(self):
        """No query string -> no prefill block at all (unchanged behaviour)."""
        html = self.client.get('/contact/', HTTP_HOST='localhost').content.decode()
        self.assertNotIn('Project of Interest', html)
        self.assertNotIn('id="formProduct"', html)

    def test_the_project_cta_is_localised(self):
        """A /fr/ project page must not show the English CTA."""
        html = self.client.get('/fr/projects/%s/' % SPORT_PROJECT,
                               HTTP_HOST='localhost').content.decode()
        blocks = CTA_BLOCK_RE.findall(html)
        self.assertEqual(2, len(blocks))
        for block in blocks:
            self.assertNotIn('Get a Quote for a Similar Project', block)
        # The link shape survives localisation: /fr/contact/ still carries it.
        self.assertIn('/fr/contact/?product=%s' % SPORT_PROJECT, html)
