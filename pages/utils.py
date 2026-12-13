"""Shared static-path helpers — single source of truth for hash-suffix stripping.

``strip_hash_suffix`` is the ONE canonical implementation (pure stdlib, no Django
imports) of the Django-upload hash-suffix stripper. ``pages.models._clean_hashed_filename``
is a retained convenience wrapper that additionally applies ``os.path.basename`` so
callers re-add the slug directory themselves. The two pure pass-through wrappers
(``pages.views.utils._clean_hashed_name`` and ``pages.seed_sync._strip_hash_suffix``)
were removed in A8 — their call sites now use ``strip_hash_suffix`` directly. The
inline ``re``-based ``_dest_name`` helpers in ``pages.models`` / ``pages.admin.project``
were also removed in A8 and routed to ``_clean_hashed_filename``. Keeping the logic
here avoids circular-import risk.
"""
import os
import re

# Django's default storage appends a 7-char alphanumeric hash when a file with
# the same name already exists, e.g. "fl1m-01_abcX123.webp".
_HASH_SUFFIX_RE = re.compile(r'_([a-zA-Z0-9]{7})$')


def strip_hash_suffix(name):
    """Strip a Django upload hash suffix from a file name.

    Matches the ``_<7 alphanumeric chars>`` token at the end of the file stem
    (e.g. ``fl1m-01_abcX123.webp`` -> ``fl1m-01.webp``). Preserves any directory
    component and returns '' for empty/None input. The extension is rejoined
    exactly as-is, so the function is safe for both bare file names and
    relative paths.
    """
    if not name:
        return ''
    name = str(name)
    stem, ext = os.path.splitext(name)
    match = _HASH_SUFFIX_RE.search(stem)
    if match:
        stem = stem[:match.start()]
    return f'{stem}{ext}'


def translate(obj, field, lang='en'):
    """Return ``obj``'s ``field`` translated into ``lang``, else the default value.

    A7 single source: ``Product.t`` / ``Project.t`` (pages.models) and the seed
    shims ``_DictProduct.t`` / ``_DictProject.t`` (pages.views.utils) all carried
    a byte-identical body. ``obj`` must expose ``.translations`` (a
    ``{lang: {field: value}}`` map) and ``field`` as an attribute; missing/empty
    translations fall back to the attribute value, so behaviour is unchanged.
    Pure stdlib (no Django import) — safe to import from models and views alike.
    """
    translations = getattr(obj, 'translations', None)
    if lang == 'en' or not translations:
        return getattr(obj, field, '')
    val = (translations.get(lang) or {}).get(field, '')
    return val if val else getattr(obj, field, '')


#: Ordered ``(PropertyValue.name, Product attribute)`` pairs emitted as the
#: Product JSON-LD ``additionalProperty`` array. Order is part of the emitted
#: contract — search engines surface the values in array order — so the pair
#: order here IS the output order.
#:
#: ``category_t`` is the translated display label the templates already render
#: (set by ``_enrich_product``); the rest are raw spec fields.
JSONLD_PROPERTY_FIELDS = (
    ('Power', 'power'),
    ('Efficacy', 'efficacy'),
    ('Output', 'output'),
    ('Beam Angle', 'beam_angle'),
    ('Protection', 'protection'),
    ('Category', 'category_t'),
    # v1.10.29: not a stored column — ``cert_meta`` is set by
    # ``_enrich_product`` from the slug rule, so it is empty (and therefore
    # skipped) on every non-English page and on products that hold no listing.
    ('Certification', 'cert_meta'),
)


def jsonld_property_pairs(obj):
    """Return the non-empty ``(label, value)`` pairs for Product JSON-LD.

    A6 single source for the Product ``additionalProperty`` array, which the
    two product templates used to hand-assemble in Django template syntax:
    each intermediate entry carried its own trailing ``{% if %},`` and only the
    final ``Category`` entry was unconditional, so deleting or re-ordering that
    last entry reproduced the P0-1 trailing-comma bug verbatim.

    Building the list in Python means an empty field is simply absent and the
    template can never emit a trailing comma. Empty/falsy values are skipped so
    the advertised property set tracks real data.

    Pure Python (no Django import) so both ``pages.models.Product`` and the
    seed shim ``pages.views.utils._DictProduct`` can use it without circular
    imports — see ``translate`` above for the same constraint.
    """
    pairs = []
    for label, field in JSONLD_PROPERTY_FIELDS:
        value = getattr(obj, field, '')
        if not value:
            continue
        pairs.append((label, str(value)))
    return pairs


# ---------------------------------------------------------------------------
# Per-page SEO (B3 batch): category keyword map + title/description formulas.
#
# Pure-Python (no Django import) so ``pages.models.Product`` / ``Project`` and
# the seed shims ``_DictProduct`` / ``_DictProject`` can import them without
# circular imports — same constraint as ``translate`` above.
#
# Design note (deliberate): ``seo_title`` / ``seo_description`` are stored
# inside the existing ``translations`` JSON (per language) — NOT as new DB
# columns. This reuses the established 3rd i18n mechanism, needs no migration,
# and needs no seed_sync schema change (``translations`` is already synced
# DB<->seed). The formulas below are the *fallback* when no explicit
# translation is set, so editors can override any page later (B4/C1 content
# work) without touching code.
# ---------------------------------------------------------------------------

#: Category -> SEO keyword phrase (English). Leading token of the product
#: <title> and folded into the meta description. Mirrors the 8
#: ``Product.CATEGORY_CHOICES`` keys; an unmapped category falls back to ''.
#:
#: Phrases are chosen against measured search demand, not internal taxonomy.
#: SPORTS_LIGHTING used to read "LED Sports Stadium Lighting" (internal label
#: 'Sports Lighting System'); SEMrush US data (2026-09-29) shows the demand sits
#: on ``stadium lights`` (2,900/mo) and ``led stadium lights`` (1,000/mo, KD 6 —
#: our best difficulty/volume trade), so the phrase was re-cut to the wording
#: buyers actually type. The old wording ranked for neither phrase exactly.
#: 2026-09-30: singular "LED Stadium Light" — the PLURAL head phrase belongs to
#: the collection pages (/projects/football/, /projects/tennis/); product-detail
#: titles take the singular family so the two page types stop bidding on the
#: same query. Descriptions keep a natural "stadium lights" mention.
CATEGORY_KEYWORD = {
    'AREA_SITE': 'LED Area & Site Lighting',
    'SPORTS_LIGHTING': 'LED Stadium Light',
    'FLOODLIGHT': 'LED Flood Lights',
    'HIGHBAY_LOWBAY': 'High Bay & Low Bay LED Lights',
    'ROADWAY': 'LED Roadway & Street Lights',
    'ACCESSORY': 'LED Lighting Accessories',
    'MODULAR': 'Modular LED Lighting',
    'OTHER': 'LED Lighting Solutions',
}

#: Per-slug SEO keyword override. B3 wired the mechanism; v1.10.20 (P2-A) fills
#: it for the M Series modules.
#:
#: WHY. Eleven products carry ``category = AREA_SITE``, so ``CATEGORY_KEYWORD``
#: put the same head phrase ``LED Area & Site Lighting`` at the front of all
#: eleven titles — including the six M Series modules, which are modular
#: *floodlights* (the repository's own copy calls them "the FL M-series
#: floodlight family"), six flood/stadium/tunnel products, and two RGB pages.
#: Those pages were bidding against each other on one generic phrase.
#:
#: The split follows the two buying intents that actually exist in the range:
#:
#: * ``fl4m`` – ``fl16m`` — 320 W and up. A buyer at this wattage is lighting
#:   a pitch or a large outdoor area, and the phrase that matches intent is
#:   "modular LED flood light". Verified against the measured demand in
#:   ``docs/keyword-inventory.csv``: ``led stadium lights`` 1,000/mo KD 6 is
#:   the best difficulty-to-volume trade recorded for this project, and
#:   ``stadium lights`` is 2,900/mo.
#: * ``fl1m`` — 80 W, 2.3 kg, EPA 0.26 sq ft. Far too small for a stadium;
#:   it is the area/site retrofit size, so the generic AREA_SITE phrase is
#:   actually correct here and no override is needed.
#:
#: The uppercase 1M/4M/6M spelling matches the range's own documentation.
SLUG_KEYWORD_OVERRIDE = {
    'fl4m': 'Modular LED Flood Light',
    'fl6m': 'Modular LED Flood Light',
    'fl9m': 'Modular LED Flood Light',
    'fl12m': 'Modular LED Flood Light',
    'fl16m': 'Modular LED Flood Light',
    'fl9m-rgbw': 'Modular LED Flood Light RGBW',
    # The RT410 is described in the repository as "Olympic-grade, HDTV-ready
    # sports lighting" but was filed under AREA_SITE, so its title opened with
    # "LED Area & Site Lighting" — a category error, not just a generic phrase.
    # It now shares the sports phrase its own copy already implies.
    'rt410-series': 'LED Stadium Light',
}

#: Category -> localised SEO keyword, for the five non-English locales.
#:
#: 🔴 v1.10.20 (P2-B). Before this, ``_seo_keyword`` fell back to
#: ``obj.t('category', lang)`` for non-English, and ``translate()`` falls back to
#: the ENGLISH value when a translation is missing — which for ``category`` is
#: the stored enum. Result: **100 of 120 non-English product pages shipped a
#: title starting with the literal string** ``AREA_SITE`` / ``FLOODLIGHT`` /
#: ``ROADWAY`` / ``ACCESSORY``. Twenty products have no ``category``
#: translation at all, and the four that do were inconsistent with
#: ``CATEGORY_KEYWORD`` anyway (``/fr/products/rt410-series/`` opened with
#: ``Projecteur``, the sidebar noun, not the category phrase).
#:
#: The strings below were originally the translated category *labels* the site
#: already shipped in ``pages/views/i18n.py`` (``_SIDEBAR_I18N``), so the title,
#: sidebar and cards could not drift. 2026-12-13 replaced the taxonomy
#: translations (``Zone et Site``, ``Bereich und Standort``, ``Территория и
#: площадка``) with the phrases buyers actually type in each market, because a
#: literal translation of "Area and Site" wins no search it would not already
#: win with the model number. ``_SIDEBAR_I18N`` was updated in the same commit
#: so the two tables still agree (guarded by
#: ``tests_seo_keywords.ProductSeoTitleLocalizedTests``).
#:
#: Every phrase is <= 28 characters so ``{keyword} {model} | SolarOne`` still
#: fits the 60-char SERP budget with the longest model (``FL12M-1000W-YYK-H-30``)
#: intact — see ``tests_seo_keywords`` for the all-locale length guard.
CATEGORY_KEYWORD_I18N = {
    'AREA_SITE': {
        'fr': 'Éclairage LED de zone', 'es': 'Iluminación LED de área',
        'de': 'LED-Flächenbeleuchtung', 'ru': 'Светодиодное освещение зон',
        'ar': 'إضاءة LED للمناطق',
    },
    'SPORTS_LIGHTING': {
        'fr': 'Éclairage sportif LED',
        'es': 'Iluminación deportiva LED',
        'de': 'LED-Sportbeleuchtung',
        'ru': 'Спортивное LED-освещение',
        'ar': 'إضاءة رياضية LED',
    },
    'FLOODLIGHT': {
        'fr': 'Projecteurs LED', 'es': 'Proyectores LED', 'de': 'LED-Flutlicht',
        'ru': 'Светодиодные прожекторы', 'ar': 'كشافات LED',
    },
    'HIGHBAY_LOWBAY': {
        'fr': 'Éclairage industriel LED', 'es': 'Iluminación industrial LED',
        'de': 'Highbay & Lowbay', 'ru': 'Промышленное LED-освещение',
        'ar': 'إضاءة صناعية LED',
    },
    'ROADWAY': {
        'fr': 'Éclairage routier LED', 'es': 'Alumbrado vial LED',
        'de': 'LED-Straßenbeleuchtung', 'ru': 'Дорожное LED-освещение',
        'ar': 'إنارة طرق LED',
    },
    'ACCESSORY': {
        'fr': 'Accessoires LED', 'es': 'Accesorios LED', 'de': 'LED-Zubehör',
        'ru': 'Аксессуары LED', 'ar': 'ملحقات LED',
    },
}

#: Project ``sport_type`` -> SEO keyword phrase (English). All 17 values of
#: ``Project.SPORT_TYPE_CHOICES`` share the OLD static suffix
#: ``{title} — SolarOne LED Lighting Project``, i.e. not one of the 22 project
#: pages carried a single category keyword. The phrase is spliced into the
#: project <title> so ``/projects/<slug>/`` holds a real commercial-intent
#: token (``led football stadium lights``, ``led tennis court lights``) instead
#: of a generic one.
#:
#: Word choice is literal, not "natural English": the buyer-facing search
#: phrases keep the modifier lowercase and the head noun capitalised exactly as
#: written in the ad copy — ``LED football Stadium Lights``, ``LED tennis Court
#: Lights``. Do not "correct" the casing; the strings are the contract that
#: ``pages/tests_project_seo_title.py`` asserts.
#:
#: Localisation: non-English locales fall back to the English phrase (same B8/E2
#: convention already used by ``_seo_keyword``); per-language keyword phrasing
#: is a later batch, not a silent regression gate.
PROJECT_CATEGORY_KEYWORD = {
    'FOOTBALL_FIELD': 'LED football Stadium Lights',
    'SOCCER_FIELD': 'LED soccer Stadium Lights',
    'BASEBALL_FIELD': 'LED baseball Field Lights',
    'TENNIS_COURTS': 'LED tennis Court Lights',
    'TENNIS': 'LED tennis Court Lights',
    'SKI_AREA': 'LED Ski Area Lights',
    'KARTING': 'LED Karting Track Lights',
    'BASKETBALL': 'LED Basketball Court Lights',
    'VELODROME': 'LED Velodrome Lights',
    'MULTI_SPORT': 'LED Multi-Sport Arena Lights',
    'FENCING': 'LED Fencing Arena Lights',
    'AQUATICS_CENTRE': 'LED Aquatics Centre Lights',
    'AIRPORT': 'LED Airport Area Lights',
    'ICE_ARENA': 'LED Ice Arena Lights',
    'CITY_EXPRESSWAY': 'LED Roadway Lights',
    'OTHER': 'LED Lighting',
}

#: Reciprocal of ``SPORT_TYPE_CHOICES`` — any key outside the 17 above is an
#: unknown value and gets no keyword.
DEFAULT_PROJECT_CATEGORY_KEYWORD = 'LED Lighting'

#: Brand token — never translated (project convention: ``SolarOne`` stays).
_SEO_BRAND = 'SolarOne'


def get_seo_override(obj, field, lang='en'):
    """Read an explicit ``seo_title`` / ``seo_description`` override from the
    object's ``translations`` map — WITHOUT going through ``translate()``.

    Why not ``translate()`` / ``obj.t()``: those fall back to
    ``getattr(obj, field)`` for English, and ``obj`` now has a method named
    ``seo_title`` / ``seo_description``, so ``getattr`` would return the bound
    method (truthy) and the override check would never fall through to the
    formula. Reading the ``translations`` dict directly sidesteps that name
    collision entirely.
    """
    translations = getattr(obj, 'translations', None)
    if not isinstance(translations, dict):
        return ''
    entry = translations.get(lang) or {}
    return (entry or {}).get(field, '') or ''


def _seo_keyword(obj, lang='en'):
    """Localized SEO keyword phrase for ``obj``.

    🔴 v1.10.20 (P2-B) — the non-English branch used to be
    ``obj.t('category', lang)``, i.e. the *translated category label*, falling
    back to the raw English value when a translation is missing. For
    ``category`` that English value is the stored enum, so a missing
    translation put ``AREA_SITE`` into the `<title>` of a French page. Measured
    before the change: 100 of 120 non-English product URLs.

    The order is now:

    1. an explicit ``translations[lang]['seo_title']`` override, handled by the
       caller (:func:`get_seo_override`);
    2. a slug override, English only (it is a search phrase, not a label);
    3. ``CATEGORY_KEYWORD_I18N[category][lang]`` — the wording the site
       already shows for that category in every locale;
    4. the English ``CATEGORY_KEYWORD[category]``;
    5. ``''`` — so the title degrades to ``{model} | SolarOne`` rather than
       inventing anything.

    ``product.category`` is deliberately NOT consulted at any point: it is an
    enum, and an enum in a `<title>` is the bug this replaces.
    """
    slug = getattr(obj, 'slug', '') or ''
    override = SLUG_KEYWORD_OVERRIDE.get(slug)
    if override and lang == 'en':
        return override
    cat = getattr(obj, 'category', '') or ''
    if lang != 'en':
        localized = CATEGORY_KEYWORD_I18N.get(cat, {}).get(lang, '')
        if localized:
            return localized
    return CATEGORY_KEYWORD.get(cat, '')


#: Per-language search phrases for the project <title> keyword — the same
#: arrangement ``CATEGORY_KEYWORD_I18N`` uses on the product side, and the fix
#: for a measured GEO gap (2026-10-30, C): every /de/, /fr/, /es/, /ru/ and
#: /ar/ project page carried an ENGLISH keyword between the em-dash and the
#: brand, because the function below returned the same value in both branches
#: of its language test.
#:
#: These are **search phrases, not translations of the English label**. German
#: queries are compound nouns ("LED-Fußballstadionbeleuchtung"), French and
#: Spanish are noun phrases, Russian and Arabic reorder the words. A literal
#: translation of "LED football Stadium Lights" would be a phrase nobody types,
#: which is worth exactly the zero searches it would win.
PROJECT_CATEGORY_KEYWORD_I18N = {
    'FOOTBALL_FIELD': {
        'de': 'LED-Fußballstadionbeleuchtung',
        'fr': 'Éclairage LED pour stades de football',
        'es': 'Iluminación LED para estadios de fútbol',
        'ru': 'Светодиодное освещение футбольных стадионов',
        'ar': 'إنارة LED لملاعب كرة القدم',
    },
    'SOCCER_FIELD': {
        'de': 'LED-Fußballfeldbeleuchtung',
        'fr': 'Éclairage LED pour terrains de football',
        'es': 'Iluminación LED para campos de fútbol',
        'ru': 'Светодиодное освещение футбольных полей',
        'ar': 'إنارة LED لملاعب كرة القدم',
    },
    'BASEBALL_FIELD': {
        'de': 'LED-Baseballfeldbeleuchtung',
        'fr': 'Éclairage LED pour terrains de baseball',
        'es': 'Iluminación LED para campos de béisbol',
        'ru': 'Светодиодное освещение бейсбольных полей',
        'ar': 'إنارة LED لملاعب البيسبول',
    },
    'TENNIS_COURTS': {
        'de': 'LED-Tennisplatzbeleuchtung',
        'fr': 'Éclairage LED pour courts de tennis',
        'es': 'Iluminación LED para pistas de tenis',
        'ru': 'Светодиодное освещение теннисных кортов',
        'ar': 'إنارة LED لملاعب التنس',
    },
    'TENNIS': {
        'de': 'LED-Tennisplatzbeleuchtung',
        'fr': 'Éclairage LED pour courts de tennis',
        'es': 'Iluminación LED para pistas de tenis',
        'ru': 'Светодиодное освещение теннисных кортов',
        'ar': 'إنارة LED لملاعب التنس',
    },
    'SKI_AREA': {
        'de': 'LED-Skipistenbeleuchtung',
        'fr': 'Éclairage LED pour domaines skiables',
        'es': 'Iluminación LED para estaciones de esquí',
        'ru': 'Светодиодное освещение горнолыжных трасс',
        'ar': 'إنارة LED لمناطق التزلج',
    },
    'KARTING': {
        'de': 'LED-Kartbahnbeleuchtung',
        'fr': 'Éclairage LED pour pistes de karting',
        'es': 'Iluminación LED para circuitos de karting',
        'ru': 'Светодиодное освещение картинговых трасс',
        'ar': 'إنارة LED لحلبات الكارتينغ',
    },
    'BASKETBALL': {
        'de': 'LED-Basketballfeldbeleuchtung',
        'fr': 'Éclairage LED pour terrains de basketball',
        'es': 'Iluminación LED para canchas de baloncesto',
        'ru': 'Светодиодное освещение баскетбольных площадок',
        'ar': 'إنارة LED لملاعب كرة السلة',
    },
    'VELODROME': {
        'de': 'LED-Radrennbahnbeleuchtung',
        'fr': 'Éclairage LED pour vélodromes',
        'es': 'Iluminación LED para velódromos',
        'ru': 'Светодиодное освещение велотреков',
        'ar': 'إنارة LED لمضمار الدراجات',
    },
    'MULTI_SPORT': {
        'de': 'LED-Multisporthallenbeleuchtung',
        'fr': 'Éclairage LED pour arènes multisports',
        'es': 'Iluminación LED para arenas multideportivas',
        'ru': 'Светодиодное освещение многофункциональных арен',
        'ar': 'إنارة LED للصالات متعددة الرياضات',
    },
    'FENCING': {
        'de': 'LED-Fechtarenenbeleuchtung',
        'fr': "Éclairage LED pour salles d'escrime",
        'es': 'Iluminación LED para salas de esgrima',
        'ru': 'Светодиодное освещение залов для фехтования',
        'ar': 'إنارة LED لصالات المبارزة',
    },
    'AQUATICS_CENTRE': {
        'de': 'LED-Schwimmhallenbeleuchtung',
        'fr': 'Éclairage LED pour centres aquatiques',
        'es': 'Iluminación LED para centros acuáticos',
        'ru': 'Светодиодное освещение водных центров',
        'ar': 'إنارة LED لمراكز الألعاب المائية',
    },
    'AIRPORT': {
        'de': 'LED-Flughafenbeleuchtung',
        'fr': 'Éclairage LED pour zones aéroportuaires',
        'es': 'Iluminación LED para zonas aeroportuarias',
        'ru': 'Светодиодное освещение территорий аэропортов',
        'ar': 'إنارة LED لمناطق المطار',
    },
    'ICE_ARENA': {
        'de': 'LED-Eishallenbeleuchtung',
        'fr': 'Éclairage LED pour patinoires',
        'es': 'Iluminación LED para pistas de hielo',
        'ru': 'Светодиодное освещение ледовых арен',
        'ar': 'إنارة LED لحلبات الجليد',
    },
    'CITY_EXPRESSWAY': {
        'de': 'LED-Straßenbeleuchtung',
        'fr': 'Éclairage LED routier',
        'es': 'Iluminación LED vial',
        'ru': 'Светодиодное дорожное освещение',
        'ar': 'إنارة LED للطرق',
    },
    'OTHER': {
        'de': 'LED-Beleuchtung',
        'fr': 'Éclairage LED',
        'es': 'Iluminación LED',
        'ru': 'Светодиодное освещение',
        'ar': 'إنارة LED',
    },
    #: Unknown/blank ``sport_type`` — keeps the middle segment non-empty and
    #: non-English for the same reason as ``DEFAULT_PROJECT_CATEGORY_KEYWORD``.
    '_DEFAULT': {
        'de': 'LED-Beleuchtung',
        'fr': 'Éclairage LED',
        'es': 'Iluminación LED',
        'ru': 'Светодиодное освещение',
        'ar': 'إنارة LED',
    },
}


def project_category_keyword(sport_type, lang='en'):
    """SEO keyword phrase for a project's ``sport_type``, in ``lang``.

    Mirrors ``_seo_keyword`` for the product side, including its i18n source:
    English takes the mapped phrase, any other locale takes
    ``PROJECT_CATEGORY_KEYWORD_I18N`` (a curated per-market search phrase, not
    a translation of the English label). Unknown/blank ``sport_type`` collapses
    to the default so the formula never emits an empty middle segment — and
    never an English one outside English.
    """
    phrase = PROJECT_CATEGORY_KEYWORD.get(sport_type, DEFAULT_PROJECT_CATEGORY_KEYWORD)
    if lang and lang != 'en':
        table = PROJECT_CATEGORY_KEYWORD_I18N.get(sport_type) or \
            PROJECT_CATEGORY_KEYWORD_I18N['_DEFAULT']
        return table.get(lang) or phrase
    return phrase


#: Hard budget for the English project ``<title>``. Google truncates the tail
#: of a <title> tag on the SERP (roughly 50–60 characters for Latin script),
#: so a longer title silently loses the keyword AND the brand. 16 of the 22
#: seeded project names alone are longer than the whole budget, hence the
#: length clamp below. Kept as a module constant so the guard test and the
#: formula can never disagree.
MAX_SEO_TITLE_LEN = 60


def _fit_project_title(title, kw, limit=MAX_SEO_TITLE_LEN):
    """Shrink ``title`` so ``{title} — {kw} | SolarOne`` fits ``limit`` chars.

    The cut happens on a **word boundary** (never mid-word) and appends an
    ellipsis, so the readable part stays a real word chain. The keyword and the
    brand — the parts worth paying for — are never shortened; only the project
    name gives way, which is safe because the full name is still rendered in
    the H1, the og:title, the breadcrumb JSON-LD and the body copy.

    Returns ``title`` untouched when it already fits (the common case).
    """
    fixed = len(f' — {kw} | {_SEO_BRAND}')
    avail = limit - fixed - 1  # -1 reserves the ellipsis
    if avail <= 0:
        return title[:max(limit - fixed, 0)]
    if len(title) <= avail:
        return title
    cut = title[:avail]
    if ' ' in cut:
        cut = cut[:cut.rindex(' ')].rstrip()
    return f'{cut}…'


def build_project_seo_title(title, sport_type='', lang='en'):
    """Project <title> formula: ``{title} — {品类词} | SolarOne`` (<= 60 chars).

    The keyword sits between the em-dash and the brand, which gives the
    commercial token a straight path to the front of the SERP line. The literal
    word ``Project`` (v1.9.1's first pass) was dropped: it cost 9 characters
    and, on the 16 longer project names, pushed the keyword past the fold.
    Brand suffix uses the ``| SolarOne`` form already shipped on the keyword
    landing pages, so project pages and landing pages agree on the separator.
    """
    kw = project_category_keyword(sport_type, lang)
    fitted = _fit_project_title(title, kw)
    return f'{fitted} — {kw} | {_SEO_BRAND}'


#: Hard budget for the English project meta description. Google renders roughly
#: the first 150-160 characters and drops the rest, so anything longer is both
#: wasted markup and a truncated SERP line.
MAX_SEO_DESCRIPTION_LEN = 160

#: Section markers the seeded project prose uses as pseudo-headings, e.g.
#: ``【Customer Profile】`` or ``[Scope of Work]``. They sit at the very front
#: of the text and used to be the first thing a searcher saw in the SERP
#: snippet. Stripped, not translated — the heading itself carries no meaning
#: once the sentence is inlined.
#:
#: 🔴 2026-12-13 — the ASCII form was the one actually shipping. The seed was
#: migrated from ``【…】`` to ``[…]`` but this regex was not, so every cleaning
#: channel (meta, body, JSON-LD) passed 20 English and 18-per-locale project
#: descriptions through untouched. CJK markers keep their old anywhere-match
#: behaviour (two Arabic bodies carry one inline); ASCII markers only match at
#: the start of a line, so a legitimate inline ``[1]`` reference is not eaten.
_SECTION_MARKER_RE = re.compile(
    r'[【〔][^】〕\r\n]*[】〕][ \t]*'
    r'|^[ \t]*\[[^\[\]\r\n]{2,60}\][ \t]*',
    re.MULTILINE,
)


def scrub_project_markers(text):
    """Drop the section markers, touching nothing else.

    Line breaks are left **exactly** as they are — no normalisation. The SERP
    channel wants one flat line (``clean_project_prose``), while rendered body
    copy relies on the author's line breaks for `nl2para` to split paragraphs.
    Turning ``\\r`` into ``\\n`` here would silently promote single breaks into
    paragraph breaks and repackage the whole body copy, so the two channels
    share only the marker deletion and each does its own whitespace handling.
    """
    return _SECTION_MARKER_RE.sub(' ', text or '')


def clean_project_prose(text):
    """Normalise seeded project prose into a single-line, marker-free string."""
    cleaned = scrub_project_markers(text)
    cleaned = cleaned.replace('\n', ' ')
    return re.sub(r'\s{2,}', ' ', cleaned).strip()


def _fit_project_description(prose, limit):
    """Cut ``prose`` to ``limit`` chars, preferring a sentence boundary.

    A sentence break is worth keeping because the snippet then ends on a full
    stop instead of mid-clause; a word boundary is the fallback; a hard cut
    only happens when a single word is longer than the whole budget. The
    ellipsis is reserved for the two lossy cases, so an exactly-fitting string
    is never decorated.
    """
    if len(prose) <= limit:
        return prose
    stop = prose.rfind('. ', 0, limit)
    if stop >= max(40, limit // 2):
        # +1 keeps the full stop: it is part of the sentence, and dropping it
        # would make the snippet look truncated even though nothing was lost.
        return prose[:stop + 1].strip()
    space = prose.rfind(' ', 0, limit)
    if space > 0:
        return f'{prose[:space].rstrip()}…'
    return f'{prose[:limit - 1].rstrip()}…'


def fit_description(prose, limit=MAX_SEO_DESCRIPTION_LEN):
    """Clamp arbitrary prose into the SERP budget on a sentence boundary.

    v1.9.7 shipped the *non-English* product descriptions unclamped: those
    branches return ``self.t('description', lang)``, which is the raw body copy
    (168-387 chars in the seed) because most products have no translated
    ``description`` at all and fall back to the English original. So ``/fr/
    products/fl6m/`` served 343 characters into a tag Google cuts at ~155,
    while the same page in English served the 156-char formula.

    The English formula cannot be reused here: it is English prose, and putting
    it on a /fr/ page would contradict the hreflang signals that page emits.
    Clamping the translated text keeps the locale's own copy and still fits the
    snippet. Sentence boundary first, word boundary as the fallback — the same
    policy ``_fit_project_description`` uses for projects.
    """
    return _fit_project_description((prose or '').strip(), limit)


def build_project_seo_description(prose, sport_type='', lang='en'):
    """Project meta description: ``{品类词} — {first sentence}`` (<= 160 chars).

    v1.9.1 left project descriptions as the raw ``description`` field, so every
    project page shipped 600-1200 characters of body copy into a tag Google
    truncates at ~155, and the snippet opened with a CJK ``【Customer Profile】``
    marker. The commercial keyword also never appeared — it only lived at the
    end of the body text.

    The keyword now leads (it is the part worth paying for and the part a
    truncation would otherwise eat last), followed by the first sentence of the
    profile, cleaned of markers and cut on a sentence/word boundary.
    """
    kw = project_category_keyword(sport_type, lang)
    body = _fit_project_description(clean_project_prose(prose),
                                    MAX_SEO_DESCRIPTION_LEN - len(kw) - 3)
    if not body:
        return f'{kw} | {_SEO_BRAND}'
    return f'{kw} — {body}'


def build_project_og_description(title, sport_type='', lang='en'):
    """Unclamped og:description: the full project name plus its category keyword.

    The meta description is deliberately clamped for the SERP, which leaves the
    shared card with a truncated sentence. Social preview has no such limit and
    no keyword budget, so it gets the readable full-name form instead.
    """
    kw = project_category_keyword(sport_type, lang)
    return f'{title} — {kw} | {_SEO_BRAND}'


def _seo_identifier(obj):
    """The unique token guaranteeing title/description uniqueness."""
    return (getattr(obj, 'model_number', '')
            or getattr(obj, 'name', '')
            or getattr(obj, 'title', '')
            or '')


def build_seo_title(obj, lang='en'):
    """B4 title formula: ``{品类词} {型号} — {关键参数} | SolarOne``.

    Keyword leads so the page ranks for the category phrase; the model/name
    identifier follows; power is appended only when not already inside the
    identifier (some ``model_number`` codes embed wattage).

    🔴 v1.10.20 (P2-C) — the result is clamped to ``MAX_SEO_TITLE_LEN`` on a
    word boundary, using the same policy the project formula already uses
    (``_fit_project_title``). ``mseries-gs`` came out at 61 characters
    ("LED Lighting Accessories Glare Shield for M series | SolarOne") because
    its ``name`` is 25 characters and has no ``model_number`` to shorten it;
    the overflow was simply over budget before. Truncation happens on the
    *identifier only* — the keyword and the brand are the parts worth paying
    for, and the full name is still rendered in the H1, the og:title, the
    breadcrumb JSON-LD and the body copy.
    """
    kw = _seo_keyword(obj, lang)
    identifier = _seo_identifier(obj)
    power = (getattr(obj, 'power', '') or '').strip()
    if kw and identifier:
        core = f'{kw} {identifier}'
    elif identifier:
        core = identifier
    elif kw:
        core = kw
    else:
        core = _SEO_BRAND
    if power and power not in core:
        core = f'{core} — {power}'
    # Word-boundary clamp; see the docstring note on MAX_SEO_TITLE_LEN use.
    fixed = len(f' | {_SEO_BRAND}')
    if kw and len(core) + fixed > MAX_SEO_TITLE_LEN:
        core = f'{kw} {_fit_project_title(identifier, kw, MAX_SEO_TITLE_LEN - fixed)}'
        if power and power not in core:
            core = f'{core} — {power}'
    return f'{core} | {_SEO_BRAND}'


#: Closing clause per category, so the tail of the meta description says
#: something true of THAT product instead of the same sentence on all 24
#: pages. Every phrase is taken from copy the repository already ships for
#: that category — see the ``description`` of the flood products ("Building
#: Security, Packing lots … display window, advertisement billboard"), the
#: high-bay products ("High school, college … Industrial Facilities, Building
#: facades"), the roadway products ("designed for streets, highways, and
#: infrastructure projects"), the VSP products ("broadcast venues") and the
#: accessory hub ("varying glare and light spill requirements").
#:
#: 🔴 v1.10.20: the old single tail — "for professional sports, industrial
#: and commercial lighting projects" — was on every page including the roadway
#: and flood lines, where "sports" is simply wrong, and 24 identical tails
#: read as boilerplate.
_CATEGORY_DESCRIPTION_TAIL = {
    'AREA_SITE': 'yards, parking lots, building facades and outdoor areas',
    'SPORTS_LIGHTING': 'stadiums, courts and broadcast venues',
    'FLOODLIGHT': 'yards, loading lots, residential areas and signage',
    'HIGHBAY_LOWBAY': 'warehouses, sports halls and industrial facilities',
    'ROADWAY': 'streets, highways and infrastructure projects',
    'ACCESSORY': 'cutting glare and light spill on existing installations',
}

#: Fallback for a category with no entry above. Neutral (no application claim)
#: rather than a claim that could be wrong.
_DEFAULT_DESCRIPTION_TAIL = 'commercial and industrial lighting projects'

#: v1.10.29 — which products may claim UL / DLC in *indexable text*.
#:
#: Before this, the certification badge's ``alt`` was the only place the words
#: "UL" and "DLC" appeared anywhere on the site: one image alt per page, which
#: carries far less weight than body copy, the meta description or structured
#: data. A North American specifier filters on these two listings (UL for
#: electrical compliance, DLC for utility-rebate eligibility), so the claim
#: belongs in indexable text — but only where it is true.
#:
#: Two tiers, not one boolean: the RGBW branch holds a UL listing but is NOT
#: DLC qualified. DLC is a rebate-eligibility claim, so printing it on those
#: three pages would misstate rebate eligibility.
#:
#: Keyed on ``slug``, which both ``Product`` and ``_DictProduct`` expose, so
#: the production seed path and the local DB path agree without a second
#: implementation.
UL_DLC_SLUGS = frozenset({
    'm-series', 'fl1m', 'fl4m', 'fl6m', 'fl9m', 'fl12m', 'fl16m',
    'rt410-series',
    'vsp-xxxxw-9m-yp', 'vsp-xxxxw-12m-yp',
})

UL_ONLY_SLUGS = frozenset({
    'rgb-rgbw', 'fl9m-rgbw', 'rt410-rgbw',
})

#: English only by decision. UL and DLC are North American listings; the
#: fr/es/de/ru/ar pages serve markets that use CE and their own schemes, so
#: they deliberately do not carry these two names.
_CERT_LINE_WITH_DLC = 'UL Listed · DLC Standard · CE · GS · IP66'
_CERT_LINE_UL_ONLY = 'UL Listed · CE · GS · IP66'

#: The meta-description form drops CE / GS / IP66: the SERP budget is 160
#: characters and the snippet has room for the two listings buyers filter on,
#: not the whole badge.
_CERT_META_WITH_DLC = 'UL Listed, DLC Standard'
_CERT_META_UL_ONLY = 'UL Listed'


def _cert_tier(slug):
    """``'both'`` for UL+DLC, ``'ul'`` for UL only, ``''`` for no claim."""
    slug = (slug or '').strip()
    if slug in UL_DLC_SLUGS:
        return 'both'
    if slug in UL_ONLY_SLUGS:
        return 'ul'
    return ''


def cert_line_for(slug, lang='en'):
    """The visible certification line for ``slug``, or ``''`` for no claim.

    Empty on every non-English locale and for any product outside the two
    sets, so callers are a plain ``{% if %}`` / truthiness check with no
    second branch that could drift out of sync with the rule above.
    """
    if lang != 'en':
        return ''
    tier = _cert_tier(slug)
    if tier == 'both':
        return _CERT_LINE_WITH_DLC
    if tier == 'ul':
        return _CERT_LINE_UL_ONLY
    return ''


def cert_meta_for(slug, lang='en'):
    """The short certification phrase for the meta description, or ``''``."""
    if lang != 'en':
        return ''
    tier = _cert_tier(slug)
    if tier == 'both':
        return _CERT_META_WITH_DLC
    if tier == 'ul':
        return _CERT_META_UL_ONLY
    return ''


def build_seo_description(obj, lang='en'):
    """B5 description formula: unique, 50–160 chars (English baseline).

    The identifier is always embedded, guaranteeing uniqueness across the 24
    product pages even when specs are sparse. Non-English callers get the
    translated ``description`` clamped by ``fit_description`` at the model
    level (see the note there); this formula stays English-only on purpose.
    """
    kw = _seo_keyword(obj, lang)
    identifier = _seo_identifier(obj)
    power = (getattr(obj, 'power', '') or '').strip()
    bit = f'{_SEO_BRAND} {identifier}'.rstrip()
    if kw:
        bit = f'{bit} {kw}'.rstrip()
    desc = bit
    if power:
        desc = f'{desc} delivers {power} of high-efficiency LED output'
    tail = _CATEGORY_DESCRIPTION_TAIL.get(
        (getattr(obj, 'category', '') or ''), _DEFAULT_DESCRIPTION_TAIL)
    desc = f'{desc} for {tail}.'
    # v1.10.29: the certification claim is NOT prepended here on purpose. All
    # 24 products carry a hand-written ``translations.en.seo_description`` and
    # ``get_seo_override`` returns that before this formula runs, so production
    # (the seed path) never reaches this line — the claim lives in the seed
    # overrides instead. Prepending it here also pushed several descriptions
    # past the clamp, which cut their shared category tail at different points
    # and broke the "one tail per category" invariant
    # (``test_descriptions_differ_by_category_tail``).
    if len(desc) > MAX_SEO_DESCRIPTION_LEN:
        # Word-boundary clamp. The old hard cut at [:157] produced snippets
        # ending mid-word ("… and commercial lighting pro..."), which wastes
        # the last three characters and reads as broken copy.
        desc = _fit_project_description(desc, MAX_SEO_DESCRIPTION_LEN)
    return desc
