"""Guard: project-detail hero text and related-product cards use the full
content column.

Two regressions, both invisible to template-source assertions because the
broken state is a *rendered* CSS cascade:

1. ``.project-citable`` carried ``max-width: 68ch``. Inside the ~926px
   sidebar-layout content column the sentence stopped at ~700px, leaving a
   ~226px empty gutter on desktop (screenshot 2026-12-19). The quotable
   sentence is the unit an AI answer lifts; it must span the column the
   carousel and the results box use.

2. ``.related-product-card img`` declares ``aspect-ratio: 16 / 9`` but had no
   explicit ``height``. On Vercel the ``img_wh`` template tag emits
   ``width="1520" height="855"`` from the hashed static file; the HTML
   presentational hint wins over the aspect-ratio, so the card grew to 933px
   (measured live) instead of 244px locally where the tag finds no file and
   emits no attributes. ``height: auto`` makes the CSS win in both
   environments while keeping the intrinsic width/height hints for CLS.

All assertions are made on the rendered <head> CSS — never on source text
(see ``tests_readtext_baseline``, frozen at 145).
"""

import re

from django.test import TestCase


URL = '/projects/football-field-led-retrofit/'


class ProjectDetailLayoutWidthTests(TestCase):
    """Rendered CSS must keep both fixes in the page_css block."""

    def _head_css(self):
        body = self.client.get(URL, HTTP_HOST='localhost').content.decode()
        head_end = body.find('</head>')
        self.assertGreater(head_end, 0, '%s: no </head> rendered' % URL)
        self.assertLess(body.find('.project-citable {'), head_end,
                        'project-citable CSS escaped <head>')
        return body[:head_end]

    def _rule(self, selector):
        head = self._head_css()
        match = re.search(re.escape(selector) + r'\s*\{([^}]*)\}', head)
        self.assertIsNotNone(match, '%s: no rendered CSS rule' % selector)
        return match.group(1)

    def test_citable_sentence_spans_the_full_content_column(self):
        rule = self._rule('.project-citable')
        self.assertIn('max-width: none;', rule,
                      'citable sentence is width-capped again — desktop '
                      'leaves an empty gutter to its right')
        self.assertNotIn('68ch', rule,
                         'the 68ch cap survived alongside the override')

    def test_related_product_image_overrides_html_height_hint(self):
        rule = self._rule('.related-product-card img')
        self.assertIn('height: auto;', rule,
                      'HTML height attribute wins again — live cards grow '
                      'to the source image height (~855px)')
        self.assertIn('aspect-ratio: 16 / 9;', rule,
                      'the 16:9 box was lost while fixing the height')
        self.assertIn('object-fit: contain;', rule,
                      'the full product shot was cropped again')
