"""Custom template tags for SEO: hreflang links, etc."""
import os
import re
from functools import lru_cache
from urllib.parse import urlsplit

from django import template
from django.conf import settings
from django.contrib.staticfiles import finders
from django.utils.safestring import mark_safe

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


def _locate_image_file(url):
    """Filesystem path for an image URL/path, or ``None`` when not locatable.

    Accepts the three shapes the templates pass: an absolute URL rooted at the
    canonical origin, a ``STATIC_URL``/``MEDIA_URL`` path, or a bare static
    name such as ``images/og-default.webp``. Returning ``None`` is a normal
    outcome — the caller then omits the size tags instead of inventing them.
    """
    if not url:
        return None
    text = str(url)
    relative = urlsplit(text).path if '://' in text else text
    static_url = settings.STATIC_URL or '/static/'
    media_url = settings.MEDIA_URL or '/media/'
    if relative.startswith(media_url):
        candidate = os.path.join(
            str(settings.MEDIA_ROOT), relative[len(media_url):])
        return candidate if os.path.isfile(candidate) else None
    if relative.startswith(static_url):
        relative = relative[len(static_url):]
    relative = relative.lstrip('/')
    found = finders.find(relative)
    if found:
        return found
    # ManifestStaticFilesStorage rewrites the URL to ``name.<12 hex>.<ext>``;
    # probe the unhashed original so the tag still resolves in production.
    directory, name = os.path.split(relative)
    unhashed = re.sub(r'\.[0-9a-f]{12}(\.[A-Za-z0-9]+)$', r'\1', name)
    if unhashed != name:
        return finders.find(os.path.join(directory, unhashed))
    return None


@lru_cache(maxsize=256)
def _image_pixel_size(url):
    """Real pixel size of the image at ``url``, read from the file header."""
    path = _locate_image_file(url)
    if not path:
        return None
    try:
        from PIL import Image
        with Image.open(path) as image:
            return image.size
    except Exception:
        # An unreadable/convertible file must not crash the page — and a wrong
        # size is worse than none, so the caller emits nothing.
        return None


@register.simple_tag
def og_image_size(url):
    """``og:image:width``/``height`` for the exact file ``og:image`` points at.

    Only emitted when the pixels can be read from the file itself. A hardcoded
    1200x630 would lie on every article/product/project card, which point at
    their own photos.
    """
    size = _image_pixel_size(url)
    if not size:
        return ''
    width, height = size
    return mark_safe(
        f'<meta property="og:image:width" content="{width}">\n'
        f'<meta property="og:image:height" content="{height}">'
    )