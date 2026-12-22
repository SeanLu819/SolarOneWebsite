import json
import re

from django.conf import settings
from django.shortcuts import redirect, render
from django.urls import reverse
from django.core.paginator import Paginator
from django.http import Http404
from django.utils.translation import get_language, gettext as _
from .common import get_common_context
from pages.redirects import redirect_target_for_project
from .i18n import (
    _get_projects_sidebar,
    _resolve_active_labels,
    _resolve_project_sidebar,
    _t,
)
from .data_loaders import get_projects, get_project_detail
from .related_links import related_products_for_project
# Maps a project's sport_type to the collection page it belongs on, so the
# project detail page can vote for that keyword page with keyword-rich anchor
# text. 'football' and 'tennis' resolve to /projects/football/ and
# /projects/tennis/; every other sport resolves to 'stadium' — the shared hub,
# /stadium-lighting/, which is the page that actually sells those venues.
#
# Until 2026-12-15 the other sports resolved to 'sports', which the template
# rendered as /products/ (the catalogue index). That threw away the one
# contextual link baseball / ski / velodrome / ice-arena pages could give the
# hub: the catalogue is not a keyword landing page, and the three venueless
# verticals are consolidated onto /stadium-lighting/ by
# docs/venue-aggregation-decision-2026-12-15.md §3.
#
# Non-sports venues (AIRPORT, ROADWAY, INFRASTRUCTURE, …) are absent from the
# table on purpose: they rank on venue-name long-tails, not on a sport keyword,
# so they render no such link at all.
SPORT_TYPE_TO_LANDING = {
    'FOOTBALL_FIELD': 'football',
    'SOCCER_FIELD': 'football',
    'TENNIS_COURTS': 'tennis',
    'TENNIS': 'tennis',
    'MULTI_SPORT': 'stadium',
    'BASEBALL_FIELD': 'stadium',
    'BASKETBALL': 'stadium',
    'ICE_ARENA': 'stadium',
    'VELODROME': 'stadium',
    'AQUATICS_CENTRE': 'stadium',
    'FENCING': 'stadium',
    'KARTING': 'stadium',
    'SKI_AREA': 'stadium',
}


def projects(request):
    context = get_common_context()
    lang = get_language()

    venue_types = _get_projects_sidebar(lang)
    context['venue_types'] = venue_types

    active_venue_type = request.GET.get('venue', '')
    active_sport_type = request.GET.get('sport', '')
    context['active_venue_type'] = active_venue_type
    context['active_sport_type'] = active_sport_type

    # 2026-12-15: projects.html gates its /stadium-lighting/ hand-off on
    # ``collection_key``, but no view ever passed it, so the block was dead
    # code. A sport-filtered listing is what a "collection view" means on this
    # page, so the active sport filter is the gate. The general index stays
    # without it on purpose — the hub is in the nav and the footer there, and
    # tests_seo_p4.StadiumPageTests pins that.
    context['collection_key'] = active_sport_type

    # A2: label lookup收口到 i18n._resolve_active_labels
    active_venue_type_label, active_sport_type_label = _resolve_active_labels(
        venue_types, active_venue_type, active_sport_type, child_key='sports',
    )
    context['active_venue_type_label'] = active_venue_type_label
    context['active_sport_type_label'] = active_sport_type_label

    projects_list = get_projects(lang, active_venue_type, active_sport_type)

    paginator = Paginator(projects_list or [], 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    context['projects'] = page_obj.object_list
    context['page_obj'] = page_obj
    return render(request, 'projects.html', context)


#: Static keyword collection pages: one URL per keyword, listing only projects
#: that actually exist.
#:
#: These exist because the obvious alternative — pointing the keyword at
#: ``/projects/?venue=OUTDOOR&sport=FOOTBALL_FIELD`` — does not work:
#:   * the enum splits a single sport across two values, so a one-value filter
#:     silently drops real projects (``SOCCER_FIELD``, and ``TENNIS`` which is
#:     INDOOR and therefore excluded by ``venue=OUTDOOR``);
#:   * ``request.path`` carries no query string, so every filtered URL renders
#:     ``<link rel="canonical" href="…/projects/">`` — Google collapses them into
#:     the unfiltered page and the keyword never owns a distinct URL.
#: A real path fixes both: indexable, self-canonical, and honest about which
#: projects belong to the keyword.
PROJECT_COLLECTION_SPORTS = {
    'football': ('FOOTBALL_FIELD', 'SOCCER_FIELD'),
    'tennis': ('TENNIS_COURTS', 'TENNIS'),
}


#: Per-sport copy + content for the unified sports-landing template
#: (``stadium_lighting.html``). Every string here is English; the builder runs
#: each through gettext so the six locales resolve (new strings fall back to
#: English until the ``.po`` files are updated — same arrangement as STADIUM_FAQ).
#: Product rosters and selection rows are written out literally, not derived:
#: they are the product decisions each keyword page exists to express, and the
#: guards in tests_project_collections.py pin them so a change is deliberate.
FOOTBALL_FAQ = [
    {
        'question': 'How many floodlights does a football pitch need?',
        'answer': (
            'It follows from the target illuminance on the pitch and the number '
            'of masts the structure allows, not a fixed fixture count. The VSP '
            'series is rated 4200 W per system, so a pitch reaches its target '
            'from fewer masts than the high-pressure scheme it replaces. Send '
            'the pitch drawing and mast height and we return a photometric layout.'
        ),
    },
    {
        'question': 'Are these lights suitable for live TV and super-slow-motion?',
        'answer': (
            'Yes. Vision Strobe Protection on the VSP series keeps the output '
            'free of the low-frequency flicker that shows up as banding in '
            'super-slow-motion replay, and the asymmetric optics keep glare out '
            'of the camera-side seating.'
        ),
    },
    {
        'question': 'What beam angles suit a football pitch?',
        'answer': (
            '12°, 18°, 30° and 50° from the same optical platform — narrow '
            'angles for the seating bowl, wider ones for the playing surface.'
        ),
    },
    {
        # Buyer search phrasing (2026-12-17): "high school football field
        # lighting requirements" is asked as "is 30 fc (≈323 lux) enough", so the answer
        # is anchored on the two delivered Maryland fields that hit exactly
        # that number, and on the 50 fc (≈538 lux) field when the level of play rises.
        'question': 'Is 30 fc (≈323 lux) enough for a high school football field?',
        'answer': (
            'Thirty foot-candles is the high school target, and it is enough '
            'when it is even: Bohemia Manor High School measures 30 fc (≈323 lux) at '
            '1.37:1 uniformity and Perryville High School 30 fc (≈323 lux) at 1.56:1, '
            'both on the original poles. An NCAA or college field asks for '
            '50 fc (≈538 lux), which McIntosh County Academy meets at 1.5:1. Tell us the '
            'level the league or the school district checks and we return the '
            'layout at that number.'
        ),
    },
    {
        # Buyer search phrasing: "football field lighting cost" is asked as
        # "can we keep the poles and swap the 1500 W metal halide one-for-one".
        # Both numbers below are the delivered retrofit facts from the seed.
        'question': (
            'Can we keep the existing poles and replace 1500 W metal halide '
            'one-for-one?'
        ),
        'answer': (
            'On both Maryland retrofits the poles stayed. Bohemia Manor '
            'replaced 40 × 1500 W metal halide with 48 × FL9M-630W, and '
            'Perryville made the same 40-to-48 swap. Reusing poles and '
            'circuits is what keeps a retrofit inside a school district '
            'budget; the number that moves the cost is the fixture count, '
            'which follows from the target illuminance rather than a price '
            'list. Send the pole layout and the current wattage and we return '
            'a like-for-like comparison for your field.'
        ),
    },
    {
        'question': 'Do you supply a photometric study for our pitch?',
        'answer': (
            'Yes. Our engineering team delivers a full photometric proposal — '
            'layout, illuminance and uniformity — within 48 hours of receiving '
            'your pitch drawing.'
        ),
    },
    {
        # v1.10.29: see pages.utils.UL_DLC_SLUGS. Scoped to the VSP series,
        # which is what this page features.
        'question': 'Are your football floodlights UL listed and DLC qualified?',
        'answer': (
            'Yes. The VSP series is UL Listed and DLC Standard qualified: UL '
            'for electrical compliance on North American sites, and DLC '
            'Standard for utility rebate programmes. Certification '
            'documentation ships with the quotation.'
        ),
    },
]

TENNIS_FAQ = [
    {
        'question': 'What lux level do tennis courts need?',
        'answer': (
            'Recreational courts run around 200–300 lux, competition 500–750 '
            'lux, and broadcast shows 1000 lux and above. We model the exact '
            'figure for your court and level of play.'
        ),
    },
    {
        'question': 'How many light poles does a tennis court need?',
        'answer': (
            'A standard singles court is lit from four corner poles or a pair '
            'of high masts; doubles and show courts vary with the surround and '
            'the broadcast requirement.'
        ),
    },
    {
        'question': 'Can these be used for indoor tennis centres?',
        'answer': (
            'Yes. The RT and RT410 high-bay models mount to the ceiling for '
            'indoor centres, while the FL and M series light the surrounding '
            'areas and covered courts.'
        ),
    },
    {
        'question': 'Are they glare-free for players?',
        'answer': (
            'Asymmetric, low-glare optics aim the light onto the court surface, '
            'not into the players’ eyes, so the ball stays readable from '
            'baseline to net.'
        ),
    },
    {
        'question': 'Are they suitable for broadcast and slow-motion?',
        'answer': (
            'The VSP series carries Vision Strobe Protection for flicker-free '
            'super-slow-motion; the modular floods cover training and club '
            'coverage without flicker.'
        ),
    },
    {
        'question': 'Do you supply a photometric study for our court?',
        'answer': (
            'Yes. Our engineering team delivers a full photometric proposal — '
            'layout, illuminance and uniformity — within 48 hours of receiving '
            'your court drawing.'
        ),
    },
    {
        # v1.10.29: this roster mixes certified and uncertified models, so
        # the answer names the series that hold the listing rather than
        # claiming it for the whole range. See pages.utils.UL_DLC_SLUGS.
        'question': 'Are the tennis court lights UL listed and DLC qualified?',
        'answer': (
            'The M Series, RT410 and VSP models are UL Listed and DLC Standard '
            'qualified; some other models in the range are not. Tell us the '
            'fixture you are specifying and we confirm the listing for that '
            'exact model before you order.'
        ),
    },
]

SPORT_LANDING_PAGES = {
    'football': {
        # 2026-12-17: the title has to hold both measured phrasings —
        # "football stadium lights" (480/mo, KD Easy) and the more common
        # "football field lighting" — and still fit the 60-char SERP budget.
        'title': 'Football Stadium Lights & Football Field Lighting | SolarOne',
        'description': (
            'Football stadium lights and football field lighting projects by '
            'SolarOne — high school, club and televised pitches with measured '
            'results.'
        ),
        'accent': 'Football Lighting',
        'h1': 'Football Stadium Lights and Football Field Lighting',
        'intro': (
            'Football stadium lights and football field lighting are the same '
            'job at three different numbers: a high school pitch is a 30 fc (≈323 lux) '
            'job — Bohemia Manor High School measures 30 fc (≈323 lux) at 1.37:1 '
            'uniformity; an NCAA field is a 50 fc (≈538 lux) job — McIntosh County '
            'Academy measures 50 fc (≈538 lux) at 1.5:1; and a televised stadium is a '
            '2000 lux (≈186 fc) job or higher — Yuanshen Sports Centre Stadium delivers '
            '2200 lux (≈204 fc). SolarOne builds the fixtures for all three: '
            'broadcast-grade VSP floodlights for televised matches, and '
            'modular LED floods from 80 W to 1280 W for training grounds, '
            'club venues and school fields.'
        ),
        'product_heading': 'Football Floodlights',
        'product_lead': (
            'Pick by level of play: professional and televised stadiums run '
            'the VSP-XXXXW series with asymmetric 12 / 18 / 30 / 50 degree '
            'optics, while training grounds, academies and club pitches run '
            'the M Series modular flood.'
        ),
        'featured_slugs': ('m-series', 'vsp-xxxxw-9m-yp'),
        # Direct inquiry CTA (2026-12-17). The football hub pre-fills the VSP
        # model its roster already features for televised pitches; tennis has
        # no key, so the shared template skips the block there.
        'inquiry_product_slug': 'vsp-xxxxw-9m-yp',
        'selection_heading': 'Choosing the Right Output',
        'selection_lead': (
            'Two numbers decide a football package: the target illuminance on '
            'the pitch and the number of masts the structure allows. This is '
            'the range our delivered football projects actually use.'
        ),
        'selection_rows': [
            # 2026-12-17: each row names the luminaire a delivered project
            # actually used and the result measured on site, instead of a
            # wattage bracket nobody can check.
            {'venue_type': 'Professional stadium, televised',
             'fixture': 'FL12M-1000W — Yuanshen: 2200 lux (≈204 fc), U0 0.8',
             'distribution': '12 / 18 / 30 / 50°', 'mounting': 'Roof rim, 30–45 m'},
            {'venue_type': 'NCAA competition field',
             'fixture': 'FL9M-720W — McIntosh: 50 fc (≈538 lux), 1.5:1',
             'distribution': '12 / 18 / 30 / 50°', 'mounting': 'Pole, 15–20 m'},
            {'venue_type': 'High school field',
             'fixture': 'FL9M-630W — Bohemia Manor: 30 fc (≈323 lux), 1.37:1',
             'distribution': '12 / 18 / 30 / 50°', 'mounting': 'Pole, 12–18 m'},
            {'venue_type': 'High school field, budget retrofit',
             'fixture': 'FL9M-630W — Perryville: 30 fc (≈323 lux), 1.56:1',
             'distribution': '12 / 18 / 30 / 50°',
             'mounting': 'Existing poles retained'},
            {'venue_type': '5-a-side / community pitch',
             'fixture': 'FL4M–FL6M, 320–480 W — 30 fc (≈323 lux) target',
             'distribution': 'Asymmetric, low glare', 'mounting': 'Pole, 6–10 m'},
        ],
        'selection_note': (
            'Full photometric data, IES files and DIALux reports are supplied '
            'on request — send the pitch drawing and mast height.'
        ),
        'venue_heading': 'Delivered Football Venue Projects',
        'venue_lead': (
            'Real football and soccer field LED lighting projects delivered '
            'worldwide — stadiums, high schools and training pitches.'
        ),
        'faq_heading': 'Football Lighting FAQ',
        'faq': FOOTBALL_FAQ,
    },
    'tennis': {
        'title': 'Tennis Court Lighting Projects | SolarOne',
        'description': (
            'Real indoor and outdoor tennis court LED lighting projects by '
            'SolarOne — club, university and competition courts with measured '
            'results.'
        ),
        'accent': 'Tennis Court Lighting',
        'h1': 'Tennis Court Lighting',
        'intro': (
            'A tennis court needs even light without glare in the players’ eyes '
            '— the ball moves fast and low. SolarOne builds for both: '
            'broadcast-grade VSP floodlights for competition show courts, and '
            'modular LED floods from 80 W to 1280 W for club, university and '
            'community courts.'
        ),
        'product_heading': 'Tennis Court Floodlights',
        'product_lead': (
            'Two platforms cover the court: the RT410 series — tunable white '
            'and RGBW for show courts and club venues — and the M Series '
            'modular flood for training and community courts.'
        ),
        'featured_slugs': ('rt410-series', 'm-series'),
        'selection_heading': 'Choosing the Right Output',
        'selection_lead': (
            'Three numbers decide a tennis package: the target lux on the court, '
            'the pole height, and whether the court is indoor or outdoor. This '
            'is the range our delivered tennis projects actually use.'
        ),
        'selection_rows': [
            # 2026-12-22: mirror the football hub — each row names a delivered
            # project and the illuminance/uniformity measured on site (seed).
            # The pickleball row stays generic: that project has no measured
            # result in the seed, and no number is invented for it.
            {'venue_type': 'University tennis courts',
             'fixture': 'RT410 series — Morgan State University: >80 fc (≈861 lux), 1.67:1, NCAA',
             'distribution': '12 / 18 / 30 / 50°', 'mounting': 'Pole, 12–18 m'},
            {'venue_type': 'Community / club courts',
             'fixture': 'RT410 series — North Creek: >30 fc (≈323 lux), 2.0:1, IES',
             'distribution': '12 / 18 / 30 / 50°', 'mounting': 'Existing poles retained'},
            {'venue_type': 'National competition courts',
             'fixture': 'National Olympic Sports Center: 500 lux (≈46 fc) (PA) / 300 lux (≈28 fc) (TA), JGJ 153-2016',
             'distribution': '12 / 18 / 30 / 50°', 'mounting': 'Pole, 12–18 m'},
            {'venue_type': 'Indoor tennis centre',
             'fixture': 'RT410FL-S — Beijing International Tennis Center: 75% uniformity, 50% saving',
             'distribution': '60 / 90 / 120°', 'mounting': 'Ceiling, 8–12 m'},
            {'venue_type': 'Padel / pickleball court',
             'fixture': 'FL4M, 320 W',
             'distribution': 'Asymmetric, low glare', 'mounting': 'Pole, 6–8 m'},
        ],
        'selection_note': (
            'Full photometric data, IES files and DIALux reports are supplied '
            'on request — send the court drawing and pole positions.'
        ),
        'venue_heading': 'Delivered Tennis Court Projects',
        'venue_lead': (
            'Real indoor and outdoor tennis court LED lighting projects '
            'delivered worldwide — club, university and competition courts.'
        ),
        'faq_heading': 'Tennis Court Lighting FAQ',
        'faq': TENNIS_FAQ,
    },
}


def projects_landing(request, key):
    """Render the unified sports-landing template for one keyword (football/tennis).

    Same template as ``/stadium-lighting/`` (``stadium_lighting.html``), driven by
    the per-sport config in ``SPORT_LANDING_PAGES``. Replaces the old case-grid
    ``projects_collection.html`` pages (now deleted).
    """
    from .views_stadium import (
        _localised_faq, build_landing_faq_jsonld, get_featured_landing_products,
        inquiry_cta_product_name,
    )

    cfg = SPORT_LANDING_PAGES[key]
    lang = get_language() or 'en'
    context = get_common_context()

    sport_types = list(PROJECT_COLLECTION_SPORTS[key])
    # No image filter and no limit: the project-collection guard asserts the page
    # lists exactly the sport's real projects, so the venues shown must be the
    # full set returned by the loader.
    venues = list(get_projects(lang, '', sport_types) or [])

    featured = get_featured_landing_products(cfg['featured_slugs'], lang)
    faq = _localised_faq(cfg['faq'], lang)
    faq_json = json.dumps(
        build_landing_faq_jsonld(
            faq, entity_id=f'{settings.CANONICAL_ORIGIN}{request.path}#faq'),
        ensure_ascii=False,
    )
    selection_rows = [
        {
            'venue_type': _(r['venue_type']),
            'fixture': _(r['fixture']),
            'distribution': _(r['distribution']),
            'mounting': _(r['mounting']),
        }
        for r in cfg['selection_rows']
    ]

    context.update({
        'page_title': _t(cfg['title'], lang),
        'page_description': _t(cfg['description'], lang),
        'landing_accent': _(cfg['accent']),
        'landing_h1': _(cfg['h1']),
        'landing_intro': _(cfg['intro']),
        'product_heading': _(cfg['product_heading']),
        'product_lead': _(cfg['product_lead']),
        'landing_products': featured,
        'landing_product_count': len(featured),
        'selection_heading': _(cfg['selection_heading']),
        'selection_lead': _(cfg['selection_lead']),
        'selection_rows': selection_rows,
        'selection_note': _(cfg['selection_note']),
        'venue_heading': _(cfg['venue_heading']),
        'venue_lead': _(cfg['venue_lead']),
        'landing_venues': venues,
        # Football and tennis venue cards carry the measured result under the
        # venue name (football 2026-12-17, tennis 2026-12-22). The stadium hub
        # shows nine venues with no per-project results, so it is excluded.
        # Projects with an empty results field (e.g. pickle-n-par-club) render
        # no line — the template gates on venue.results_t.
        'show_venue_results': key in ('football', 'tennis'),
        # SEO internal link: the keyword pages point back to the stadium hub so
        # /stadium-lighting/ is never an orphan. The hub page itself does not set
        # this, so it never links to itself.
        'hub_link_url': reverse('stadium_lighting'),
        'faq_items': faq,
        'faq_json': faq_json,
        'faq_heading': _(cfg['faq_heading']),
    })
    inquiry_slug = cfg.get('inquiry_product_slug', '')
    if inquiry_slug:
        context.update({
            'inquiry_product_slug': inquiry_slug,
            'inquiry_product_name': inquiry_cta_product_name(
                featured, inquiry_slug),
        })
    return render(request, 'stadium_lighting.html', context)



def projects_football(request):
    """/projects/football/ — football + soccer field landing (product + project)."""
    return projects_landing(request, 'football')


def projects_tennis(request):
    """/projects/tennis/ — tennis court landing (product + project)."""
    return projects_landing(request, 'tennis')


# ---------------------------------------------------------------------------
# GEO (2026-10-30, A): a quotable sentence + a page-level FAQPage per project
#
# An AI answer that cites a page lifts a *sentence*, not a template. These two
# builders turn data the project already carries into text that can stand on
# its own: the brand, the venue, the place and the measured numbers in one
# line, plus two or three Q&A answerable from the same data. Nothing is
# invented: a project with no measured results gets no results pair, and a
# project with no linked luminaires gets no product pair.
#
# Every slot is already-localised data: title / location / results carry
# per-language translations, the venue and application labels go through
# gettext, and product names go through their own translation channel. The
# frames are gettext msgids with named placeholders, translated in all six
# languages (locale/*/LC_MESSAGES/django.po).
#
#: A real sentence boundary: ". " followed by a capital, a digit or an opening
#: quote. Splitting on every "." would cut a measurement in half, because the
#: numbers arrive as "2200 lux (≈204 fc) avg., U0=0.8, Ra>80".
_SENTENCE_BOUNDARY = re.compile(r'(?<=[.!?])\s+(?=[A-Z0-9(\u201c"])')


def _scrub_flat(text):
    """One clean line of project prose: seeded CJK markers off, runs collapsed."""
    from pages.utils import scrub_project_markers

    return re.sub(r'\s+', ' ', scrub_project_markers((text or '').strip())).strip()


def _first_sentence(text, limit=260):
    """The quotable unit for the GEO lead line.

    ``results`` runs to 390 characters, so the lead cannot take the whole
    field; but it must not stop at the first "." either (see
    ``_SENTENCE_BOUNDARY``). Falls back to a clean cut before ``limit``.
    """
    t = _scrub_flat(text)
    if not t:
        return ''
    m = _SENTENCE_BOUNDARY.search(t)
    if m and m.start() >= 25:
        head = t[:m.start()].strip()
        return head if head.endswith(('.', '!', '?')) else head + '.'
    if len(t) <= limit:
        return t if t.endswith(('.', '!', '?')) else t + '.'
    cut = t[:limit]
    for sep in ('; ', ' \u2014 ', ', '):
        idx = cut.rfind(sep)
        if idx > 80:
            return cut[:idx].rstrip(' ,;-\u2014') + '.'
    return cut.rsplit(' ', 1)[0].rstrip(' ,;-\u2014') + '.'


def _project_citable_sentence(project, venue_label, sport_label):
    """One self-contained sentence an AI answer can lift verbatim.

    Brand + venue + place + the measured number, in that order: the four things
    a citation needs and the four things this page alone can attest. Empty when
    the project has no title, so no page ever ships a half-built sentence.
    """
    title = _scrub_flat(getattr(project, 'title_t', ''))
    location = _scrub_flat(getattr(project, 'location_t', ''))
    if not title:
        return ''
    sentence = _(
        'SolarOne supplied the LED lighting for %(title)s in %(location)s'
        ' (%(application)s).'
    ) % {
        'title': title,
        'location': location,
        'application': (sport_label or venue_label or '').strip(),
    }
    results = _first_sentence(getattr(project, 'results_t', ''))
    if results:
        sentence += ' ' + _('Measured on site: %(results)s') % {'results': results}
    return sentence


def _project_faq(project, venue_label, sport_label, related):
    """Two or three Q&A built from what this project page actually states.

    Deliberately data-derived rather than a constant list: 22 projects cannot
    share six canned answers, and a canned answer that contradicts the page is
    worse than no FAQ (a structured-data lie). Pairs drop out when their data
    is missing instead of being padded with boilerplate.
    """
    title = _scrub_flat(getattr(project, 'title_t', ''))
    location = _scrub_flat(getattr(project, 'location_t', ''))
    if not title:
        return []

    faq = []
    results = _scrub_flat(getattr(project, 'results_t', ''))
    if results:
        faq.append({
            'question': _('What lighting results were measured at %(title)s?')
                        % {'title': title},
            'answer': results,
        })

    faq.append({
        'question': _('Where is %(title)s and what kind of venue is it?')
                    % {'title': title},
        'answer': _(
            '%(title)s is in %(location)s. Venue type: %(venue)s.'
            ' Application: %(application)s.'
        ) % {
            'title': title,
            'location': location,
            'venue': (venue_label or '').strip(),
            'application': (sport_label or '').strip(),
        },
    })

    names = [_scrub_flat(getattr(p, 'name_t', '')) for p in (related or [])]
    names = [n for n in names if n]
    if names:
        faq.append({
            'question': _('Which SolarOne luminaires are used at %(title)s?')
                        % {'title': title},
            'answer': _('The project uses these SolarOne luminaires: %(names)s.')
                      % {'names': ', '.join(names)},
        })
    return faq


def project_detail(request, slug):
    """Project detail page with backend-managed text and image carousel."""
    context = get_common_context()
    lang = get_language()

    venue_types = _get_projects_sidebar(lang)
    context['venue_types'] = venue_types

    project = get_project_detail(slug, lang)

    if project:
        context['project'] = project
        context['gallery'] = project.gallery
        active_venue_type, active_sport_type = _resolve_project_sidebar(
            getattr(project, 'sport_type', ''), lang,
            db_venue_type=getattr(project, 'venue_type', ''),
        )
        context['active_venue_type'] = active_venue_type
        context['active_sport_type'] = active_sport_type

        # A2: label lookup收口到 i18n._resolve_active_labels
        active_venue_type_label, active_sport_type_label = _resolve_active_labels(
            venue_types, active_venue_type, active_sport_type, child_key='sports',
        )
        context['active_venue_type_label'] = active_venue_type_label
        context['active_sport_type_label'] = active_sport_type_label

        # Internal anchor-text vote for the Tier-1/2 keyword landing pages.
        context['related_landing'] = SPORT_TYPE_TO_LANDING.get(
            getattr(project, 'sport_type', ''))

        # B2: cross-link to products whose category matches this
        # project's sport/venue type (breaks the content islands).
        context['related_products'] = related_products_for_project(project, lang)

        # GEO (2026-10-30, A): the quotable lead sentence and a page-level
        # FAQPage. Both are built here, in Python, from data this page
        # already states, and the JSON-LD is dumped with json.dumps so the
        # template only has to inject it whole (JSON-LD iron law).
        from .views_products import build_product_faq_jsonld

        faq = _project_faq(project, active_venue_type_label,
                           active_sport_type_label, context['related_products'])
        context['citable_sentence'] = _project_citable_sentence(
            project, active_venue_type_label, active_sport_type_label)
        context['faq_items'] = faq
        context['faq_json'] = json.dumps(
            build_product_faq_jsonld(
                faq,
                entity_id='%s%s#faq' % (settings.CANONICAL_ORIGIN, request.path),
            ),
            ensure_ascii=False,
        ) if faq else ''

    else:
        # S2: an unresolvable slug may simply be a page that was renamed. Only
        # consulted on a miss, so a registered redirect can never shadow a live
        # page. `redirect()` reverses, which keeps the visitor's language
        # prefix — building the path by hand would drop /fr/ back to English.
        moved = redirect_target_for_project(slug)
        if moved:
            return redirect('project_detail', moved, permanent=True)

        # v1.9.7: unknown slug with no redirect entry must be a REAL 404, the
        # same contract the product side got in v1.8.2. Previously this fell
        # through to `render(request, 'project_detail.html')` with no project
        # in context, which produced a 200 "Project Not Found" page carrying a
        # self-referencing canonical — a soft 404. That lets Google index any
        # fabricated /projects/<garbage>/ URL and judge the site low quality.
        # Verified live 2026-10-03 before the fix:
        #   /projects/does-not-exist-xyz/ -> 200 + <title>Project Not Found.
        # Raising here keeps the redirect table above authoritative: a renamed
        # page still 301s, only genuinely unknown slugs 404.
        raise Http404('No project matches the given slug.')

    return render(request, 'project_detail.html', context)