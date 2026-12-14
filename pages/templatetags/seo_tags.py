"""Custom template tags for SEO: hreflang links, etc."""
from django import template
from django.conf import settings
from django.utils.safestring import mark_safe

from pages.image_variants import intrinsic_size

register = template.Library()


#: Open Graph wants ``language_TERRITORY`` (``fr_FR``), not the bare Django
#: language code (``fr``). The territory is the one Facebook itself uses for
#: each language: for Arabic that is ``ar_AR`` — the site serves Arabic to a
#: worldwide audience, so no single country is more truthful than that id.
OG_LOCALE_BY_LANGUAGE = {
    'en': 'en_US',
    'fr': 'fr_FR',
    'es': 'es_ES',
    'de': 'de_DE',
    'ru': 'ru_RU',
    'ar': 'ar_AR',
}


def _strip_lang_prefix(path):
    """Strip the language prefix from a URL path.

    E.g., '/fr/products/'  -> '/products/'
          '/fr/'           -> '/'
          '/'              -> '/'
          '/products/'     -> '/products/'
    """
    for code, _ in settings.LANGUAGES:
        if code == 'en':
            continue
        prefix = f'/{code}'
        if path == prefix or path.startswith(f'{prefix}/'):
            stripped = path[len(prefix):]
            return stripped if stripped else '/'
    return path


@register.simple_tag(takes_context=True)
def hreflang_links(context):
    """Render <link rel="alternate" hreflang="..."> tags for all languages."""
    request = context.get('request')
    if not request:
        return ''

    origin = settings.CANONICAL_ORIGIN
    clean_path = _strip_lang_prefix(request.path)

    links = []
    for code, _name in settings.LANGUAGES:
        if code == 'en':
            url = f'{origin}{clean_path}'
        else:
            url = f'{origin}/{code}{clean_path}'
        links.append(f'<link rel="alternate" hreflang="{code}" href="{url}">')

    # x-default points to the English (default) version
    x_default_url = f'{origin}{clean_path}'
    links.append(f'<link rel="alternate" hreflang="x-default" href="{x_default_url}">')

    return mark_safe('\n  '.join(links))


@register.simple_tag(takes_context=True)
def lang_url(context, code):
    """Localized URL of the CURRENT page for one language.

    Powers the language switcher's real `href` (no JS required, middle-click,
    new tab and crawlers all work). Mirrors `hreflang_links`: English keeps the
    unprefixed path, every other locale gets its `/code` prefix.
    """
    request = context.get('request')
    clean_path = _strip_lang_prefix(request.path if request else '/')
    if code == 'en':
        return clean_path
    return f'/{code}{clean_path}'


def _current_language(context):
    """Language code for the page being rendered (``LANGUAGE_CODE`` context)."""
    return (context.get('LANGUAGE_CODE') or 'en').split('-')[0]


@register.simple_tag(takes_context=True)
def og_locale(context):
    """``og:locale`` value — ``fr_FR`` rather than a bare ``fr``."""
    return OG_LOCALE_BY_LANGUAGE.get(_current_language(context), 'en_US')


@register.simple_tag(takes_context=True)
def og_locale_alternates(context):
    """``og:locale:alternate`` tags for the other five languages.

    ``hreflang`` already tells crawlers about the translations; this is the
    Open Graph counterpart, which consumers such as Facebook read when they
    build a share card for a translated URL.
    """
    current = _current_language(context)
    tags = [
        f'<meta property="og:locale:alternate" content="{locale}">'
        for code, locale in OG_LOCALE_BY_LANGUAGE.items()
        if code != current
    ]
    return mark_safe('\n  '.join(tags))


@register.simple_tag
def og_image_size(url):
    """``og:image:width``/``height`` for the exact file ``og:image`` points at.

    Resolution follows ``pages.image_variants.intrinsic_size``:

    1. the build-time ``IMAGE_SIZES`` map in ``pages/static_index_data.py``
       (written by ``pages/static_index.py``), then
    2. the committed source tree on disk (local dev / CI).

    🔴 Step 1 is not optional (production fix, 2026-12-14). ``vercel.json``
    keeps ``static/**`` out of the serverless function bundle, so on Vercel the
    bundled map is the only source. The first version of this tag used
    ``finders.find`` + Pillow alone: ``og:image`` and ``og:image:alt`` shipped
    while both size tags silently vanished online, and every guard stayed green
    because local/CI always has the source tree. Do not reintroduce a disk-only
    lookup here.

    A hardcoded 1200x630 would lie on article/product/project cards, which point
    at their own photos, so nothing is emitted when neither source can answer.
    """
    size = intrinsic_size(url)
    if not size:
        return ''
    width, height = size
    return mark_safe(
        f'<meta property="og:image:width" content="{width}">\n'
        f'<meta property="og:image:height" content="{height}">'
    )