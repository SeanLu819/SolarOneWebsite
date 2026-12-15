"""
Unified seed data sync tool — the single source of truth for generating
seed_data.json and pages/seed_data.py.

Supports two modes, both **explicit** (no default direction):
  1. ``--from-db``:     Read from database, merge with existing seed image paths,
                        write seed_data.json + pages/seed_data.py.
                        Previously the default, and previously triggered by every
                        admin save — both silently overwrote handwritten seed
                        content, so both are now opt-in only.

  2. ``--json [--repair]``: Read from seed_data.json, write pages/seed_data.py.
                        Used by build.sh on Vercel (no DB available). Read-only
                        unless ``--repair`` is passed (rewrites broken project
                        covers / fills missing pdf_url in memory only).

ALL product and project fields are handled — no more missing fields.
Image paths are always resolved against static/ so the seed contains
canonical paths like 'images/products/fl1m/fl1m-01.webp'.
"""
import json
import logging
import os
import sys

from django.db import models
from pages.static_scan import source_file_set
from pages.utils import strip_hash_suffix

logger = logging.getLogger(__name__)


def _resolve_static_path(db_path, slug, asset_type='products', field_name=''):
    """Resolve a DB upload path to the canonical static path.

    DB stores something like 'products/banners/fl1m-bar-1_abcX123.webp'
    We want: 'images/products/fl1m/fl1m-bar-1.webp'

    When field_name is 'image' (product card image) and the DB path
    looks like a banner ('bar'/'banner' in name), prefer non-banner files
    in the slug directory. This prevents banner images from leaking into
    the product card image slot.
    """
    if not db_path:
        return ''
    db_path = str(db_path).replace('\\', '/')
    raw_filename = os.path.basename(db_path)
    clean_filename = strip_hash_suffix(raw_filename)

    is_banner_like = any(kw in clean_filename.lower() for kw in ('bar', 'banner', 'barnner'))

    # When slug == asset_type (e.g. both 'products_page'), skip the slug
    # subdirectory to avoid double paths like 'images/products_page/products_page/'
    subdir = '' if slug == asset_type else f'{slug}/'

    candidates = []
    if field_name == 'image' and is_banner_like:
        dir_path = f'images/{asset_type}/{subdir}'
        files_in_dir = _list_static_dir(dir_path)
        non_banner = [f for f in files_in_dir
                      if not any(kw in f.lower() for kw in ('bar', 'banner', 'barnner', '3d-view', 'dimension', 'beamangle', 'ordering', 'cert'))]
        if non_banner:
            non_banner.sort(key=lambda f: (0 if clean_filename.split('.')[0].lower() in f.lower() else 1, f))
            candidates.append(f'{dir_path}{non_banner[0]}')
        candidates.extend([
            f'images/{asset_type}/{subdir}{clean_filename}',
            f'images/{asset_type}/{subdir}{raw_filename}',
            f'images/{asset_type}/{clean_filename}',
            f'images/{asset_type}/{raw_filename}',
            f'images/{db_path}',
        ])
    else:
        candidates = [
            f'images/{asset_type}/{subdir}{clean_filename}',
            f'images/{asset_type}/{subdir}{raw_filename}',
            f'images/{asset_type}/{clean_filename}',
            f'images/{asset_type}/{raw_filename}',
            f'images/{db_path}',
        ]

    seen = set()
    for candidate in candidates:
        if not candidate or candidate in seen:
            continue
        seen.add(candidate)
        if _static_file_exists(candidate):
            return candidate

    # 🔴 v1.9.9：不许再凭空合成路径。旧实现兜底返回
    # ``images/{asset_type}/{slug}/{clean_filename}`` —— 哪怕这个文件根本不存在
    # （``staticfiles/`` 里恰好有同名的陈旧副本时就会命中这条兜底）。seed 一旦写入
    # 幽灵路径，生产就 404；返回空串让渲染层回落到各自视图里真实的兜底图。
    return ''


def _list_static_dir(rel_dir):
    """List image files in a static directory.

    🔴 v1.10.47 — 与 ``_static_file_exists`` **同一口径**：只认真源
    （``STATICFILES_DIRS``，即仓库里的 ``static/``），经由
    ``source_file_set`` 统一计算。

    旧实现先查 ``STATIC_ROOT``（``staticfiles/`` 的上一轮 collectstatic
    快照）且第一个存在的目录就 ``break``，于是同一轮里「目录里有哪些文件」
    来自快照、而「这个文件在不在」来自真源 —— 两个口径打架时产品卡会挑中
    只存在于快照里的旧封面名，seed 写进幽灵路径，线上 404。
    """
    prefix = rel_dir.strip('/').replace('\\', '/') + '/'
    names = []
    for rel in _static_file_set():
        if not rel.startswith(prefix):
            continue
        name = rel[len(prefix):]
        if '/' in name:
            continue
        if name.lower().endswith(('.webp', '.jpg', '.jpeg', '.png', '.gif')):
            names.append(name)
    return sorted(names)


_static_cache = None
_static_cache_base = None


def _static_file_set(base_dir=None):
    """Cached set of static-relative paths — the single existence predicate.

    Both ``_static_file_exists`` and ``_list_static_dir`` read this, so the
    directory listing and the per-file check can never disagree about which
    tree is authoritative (see ``pages.static_scan.source_file_set``).
    """
    global _static_cache, _static_cache_base
    if _static_cache is None or _static_cache_base != base_dir:
        _static_cache = source_file_set(base_dir)
        _static_cache_base = base_dir
    return _static_cache


def _static_file_exists(rel_path, base_dir=None):
    """Check if a file exists in the **source** static directory (cached).

    🔴 v1.9.9：真源（``static/``）里没有的文件一律算不存在。``STATIC_ROOT``
    （``staticfiles/``）是上一轮 collectstatic 的快照，不能参与"存在"判定 ——
    见 ``pages.static_scan.source_file_set`` 的事故说明。
    """
    return rel_path in _static_file_set(base_dir)


def _product_gallery_paths(product):
    """Return list of canonical static paths for a product's gallery images."""
    paths = []
    try:
        for img in product.images.all().order_by('order', 'pk'):
            fname = getattr(img.image, 'name', '')
            if fname:
                resolved = _resolve_static_path(fname, product.slug, 'products')
                if resolved and resolved not in paths:
                    paths.append(resolved)
    except Exception:
        pass
    return paths


def _project_gallery_paths(project):
    """Return list of canonical static paths for a project's gallery images."""
    paths = []
    try:
        for img in project.images.all().order_by('order', 'pk'):
            fname = getattr(img.image, 'name', '')
            if fname:
                resolved = _resolve_static_path(fname, project.slug, 'projects')
                if resolved and resolved not in paths:
                    paths.append(resolved)
    except Exception:
        pass
    return paths


def _news_gallery_dicts(article):
    """Return the ``NewsImage`` rows of an article as seed dicts.

    Same contract as the product/project ``gallery`` lists — canonical static
    paths — but each entry also carries the editor-written ``alt``/``caption``
    and the ``order``, because the news card renders a figure per image and the
    alt text is the only accessibility copy on the card.
    The v1.10.32 ``alt_translations``/``caption_translations`` blocks
    ride along whenever non-empty: production reads the seed, so the
    DB->seed round-trip is the only copy that matters (2026-10-22
    regression: dropping them silently stripped five-language alt/caption
    from two articles on the next admin save).
    """
    entries = []
    try:
        for img in article.images.all().order_by('order', 'pk'):
            fname = getattr(img.image, 'name', '')
            if not fname:
                continue
            entry = {
                'image': _resolve_static_path(
                    fname, article.slug, 'news', field_name='image'),
                'alt': img.alt_text or '',
                'caption': img.caption or '',
                'order': img.order,
            }
            if img.width:
                entry['width'] = img.width
            if img.height:
                entry['height'] = img.height
            if img.alt_translations:
                entry['alt_translations'] = img.alt_translations
            if img.caption_translations:
                entry['caption_translations'] = img.caption_translations
            entries.append(entry)
    except Exception:
        pass
    return entries


def _product_to_dict(product):
    """Convert a Product model instance to a seed dict with ALL fields."""
    slug = product.slug

    # Resolve all image fields
    image_fields = [
        'image', 'banner_image', 'dimension_image',
        'beam_angle_image', 'ordering_image', 'cert_image',
    ]
    resolved_images = {}
    for field in image_fields:
        f = getattr(product, field, None)
        fname = getattr(f, 'name', '') if f else ''
        resolved_images[field] = _resolve_static_path(fname, slug, 'products', field_name=field) if fname else ''

    gallery = _product_gallery_paths(product)

    # 封面优先用「从轮播图选中的封面」(cover_image)：它本就是轮播图之一，
    # 写进 image 即复用同一静态文件，生产 seed 路径零新增文件。
    cover = getattr(product, 'cover_image', None)
    cover_img = getattr(cover, 'image', None) if cover else None
    if cover_img and getattr(cover_img, 'name', ''):
        resolved_images['image'] = _resolve_static_path(
            cover_img.name, slug, 'products', field_name='image')

    return {
        'pk': product.pk,
        'name': product.name,
        'slug': slug,
        'category': product.category,
        'description': product.description,
        'power': product.power or '',
        'efficacy': product.efficacy or '',
        'output': product.output or '',
        'beam_angle': product.beam_angle or '',
        'protection': product.protection or '',
        'image': resolved_images['image'],
        'banner_image': resolved_images['banner_image'],
        'dimension_image': resolved_images['dimension_image'],
        'beam_angle_image': resolved_images['beam_angle_image'],
        'ordering_image': resolved_images['ordering_image'],
        'cert_image': resolved_images['cert_image'],
        'order': product.order,
        'is_active': product.is_active,
        'page_layout': product.page_layout,
        'parent_slug': product.parent.slug if product.parent else '',
        'translations': product.translations if isinstance(product.translations, dict) else {},
        'gallery': gallery,
        'specs': product.specs if isinstance(product.specs, list) else [],
        'energy_data': product.energy_data if isinstance(product.energy_data, list) else [],
        'model_number': product.model_number or '',
        'ordering_info': product.ordering_info if isinstance(product.ordering_info, list) else [],
        # Manual 'Application Cases' picked in the admin (v1.10.26). Ordered by
        # Project.Meta so the export is deterministic. The pk guard keeps the
        # exporter total: an UNSAVED Product (QA probes, dry runs) has no M2M
        # table yet and ``.all()`` would raise ValueError instead of exporting.
        'application_case_slugs': (
            [x.slug for x in product.application_cases.all()]
            if product.pk else []),
    }


def _resolve_project_pdf(project, base_dir=None):
    """Resolve the PDF URL for a project.

    Priority:
    1. project.pdf_static (explicit static path set in admin)
    2. project.pdf_file (uploaded file, resolve to static if copied)
    3. Auto-discover in static/files/ using slug-based naming
    """
    slug = getattr(project, 'slug', '')
    if not slug:
        return ''

    # 1. Explicit pdf_static field
    pdf_static = getattr(project, 'pdf_static', '') or ''
    if pdf_static:
        return pdf_static

    # 2. Uploaded pdf_file - check if it exists in static files dir
    pdf_file = getattr(project, 'pdf_file', None)
    if pdf_file and getattr(pdf_file, 'name', ''):
        fname = os.path.basename(pdf_file.name)
        candidate = f'files/{fname}'
        if _static_file_exists(candidate, base_dir):
            return candidate

    # 3. Auto-discover: slug_underscored.pdf in files/
    auto_name = slug.replace('-', '_') + '.pdf'
    candidate = f'files/{auto_name}'
    if _static_file_exists(candidate, base_dir):
        return candidate

    return ''


def _project_to_dict(project):
    """Convert a Project model instance to a seed dict with ALL fields."""
    slug = project.slug

    cover = getattr(project, 'cover_image', None)
    cover_img = getattr(cover, 'image', None) if cover else None
    img = cover_img if (cover_img and getattr(cover_img, 'name', '')) else getattr(project, 'image', None)
    image_path = ''
    if img and getattr(img, 'name', ''):
        image_path = _resolve_static_path(img.name, slug, 'projects')

    gallery = _project_gallery_paths(project)
    pdf_url = _resolve_project_pdf(project)
    # Manual "Related Products". ``.all()`` follows Product.Meta.order, so
    # the exported order is deterministic (no set iteration anywhere).
    related_slugs = [x.slug for x in project.related_products.all()]

    return {
        'pk': project.pk,
        'title': project.title,
        'location': project.location,
        'slug': slug,
        'venue_type': project.venue_type,
        'sport_type': project.sport_type,
        'description': project.description,
        'results': project.results or '',
        'image': image_path,
        'order': project.order,
        'translations': project.translations if isinstance(project.translations, dict) else {},
        'gallery': gallery,
        'pdf_url': pdf_url,
        'social_video_url': project.social_video_url or '',
        'related_product_slugs': related_slugs,
    }


def _news_to_dict(article):
    """Convert a NewsArticle model instance to a seed dict.

    Mirrors the product/project convention: the uploaded image is resolved to a
    static-relative path so it is served from the edge CDN on Vercel (where the
    database is never touched for content). ``published_at`` is serialized as an
    ISO-8601 string; ``is_published`` is carried so the production view can filter
    exactly like the local DB query (``filter(is_published=True)``).
    """
    img = getattr(article, 'image', None)
    image_path = ''
    if img and getattr(img, 'name', ''):
        image_path = _resolve_static_path(img.name, article.slug, 'news', field_name='image')
    return {
        'slug': article.slug,
        'title': article.title,
        'category': article.category,
        'summary': article.summary or '',
        'content': article.content,
        'image': image_path,
        'images': _news_gallery_dicts(article),
        'published_at': article.published_at.isoformat() if article.published_at else '',
        'is_published': bool(article.is_published),
        # Exporting ``translations`` is a correctness requirement, not a nicety:
        # the admin save hook re-runs this sync, so omitting the field would wipe
        # the five languages from the committed seed on the next save.
        'translations': article.translations or {},
    }


def _json_to_python_literals(seed_data, indent=2):
    """Serialise ``seed_data`` to Python-literal source, safely.

    Equivalent to ``json.dumps(...)`` followed by replacing the bare words
    ``true``/``false``/``null`` with ``True``/``False``/``None`` — except the
    replacement is **structure-aware**, so those words inside string values are
    left untouched.

    Why this exists (v1.9.9): the naive replace corrupted real copy. Live proof:
    ``projects[13].description`` contains ``a true "shadowless" effect``; the
    naive version emitted ``a True "shadowless" effect`` into
    ``pages/seed_data.py``, and since ``build.sh`` re-runs this generator on
    every Vercel build and Vercel serves from that artifact (no DB), the typo
    shipped to production. A description guard on the *other* truth source
    (seed_data.json) can never catch it — the corruption only exists in the
    generated artifact.

    Implementation: walk the JSON text produced by ``json.dumps``, tracking
    whether we are inside a string literal. Inside a string, everything is
    emitted verbatim (escapes already applied by json.dumps). Outside one, the
    bare literals are substituted.
    """
    text = json.dumps(seed_data, ensure_ascii=False, indent=indent)
    out = []
    in_string = False
    escaped = False
    i = 0
    n = len(text)
    literal_map = {'true': 'True', 'false': 'False', 'null': 'None'}
    while i < n:
        ch = text[i]
        if in_string:
            out.append(ch)
            if escaped:
                escaped = False
            elif ch == '\\':
                escaped = True
            elif ch == '"':
                in_string = False
            i += 1
            continue
        if ch == '"':
            in_string = True
            out.append(ch)
            i += 1
            continue
        matched = False
        for word, replacement in literal_map.items():
            # Only substitute whole words, so a key like `"nullable":` or an
            # identifier-ish substring is never touched.
            if text.startswith(word, i):
                before = text[i - 1] if i > 0 else ''
                after = text[i + len(word)] if i + len(word) < n else ''
                if not (before.isalnum() or before == '_') and \
                        not (after.isalnum() or after == '_'):
                    out.append(replacement)
                    i += len(word)
                    matched = True
                    break
        if matched:
            continue
        out.append(ch)
        i += 1
    return ''.join(out)


def _write_seed_files(seed_data, base_dir=None, write_json=True):
    """Write seed_data.json and/or pages/seed_data.py from a seed dict.

    ``write_json`` should be True only when the database is the source of truth
    (DB mode). In JSON mode seed_data.json IS the source of truth, so we only
    regenerate the embedded Python module and never write back to the JSON.
    """
    if base_dir is None:
        base_dir = _seed_base_dir()

    py_path = os.path.join(base_dir, 'pages', 'seed_data.py')

    if write_json:
        json_path = os.path.join(base_dir, 'seed_data.json')
        # 🔴 v1.10.47 — seed_data.json 是 CRLF-only（仓库约定，且写前要做字节
        # 往返校验）。文本模式的行尾由 os.linesep 决定：Windows 上恰好是 CRLF，
        # Linux/CI 上 `--from-db` 会写成 LF，一次导出就把整文件行尾翻转。
        # 这里显式二进制写入并统一成 CRLF，与平台无关。
        payload = json.dumps(seed_data, ensure_ascii=False, indent=2) + '\n'
        with open(json_path, 'wb') as f:
            f.write(payload.replace('\n', '\r\n').encode('utf-8'))

    # Write Python module (use repr for proper Python booleans)
    #
    # 🔴 v1.9.9 — 旧的naive 字符串替换会**污染字符串内容**。
    # `json.dumps` 出来的 JSON 里，`true` / `false` / `null` 既可能是字面量，
    # 也可能出现在**引号内的文案**里。直接 `.replace('true','True')` 分不清两者。
    # 线上实证（2026-10-03）：`projects[13].description` 里的
    # `a true "shadowless" effect` 被改成 `a True "shadowless" effect` ——
    # seed_data.json 里是 `true`，构建产物 pages/seed_data.py 里变成 `True`，
    # 而 build.sh 每次 Vercel 构建都跑这段生成器 ⇒ 错别字已经在线上。
    # 项目详情页那句文案就是从 seed_data.py 读的（Vercel 无 DB）。
    #
    # 正解：只替换 JSON **结构位置**上的字面量，遇到字符串就整段跳过。
    # 用 json.JSONEncoder + 自定义分隔符不可行（引号内也可能有同样字符），
    # 所以改成自己扫一遍：识别字符串边界，跳过其中内容，只改外面的裸词。
    py_data = _json_to_python_literals(seed_data, indent=2)

    # Insert section header comments above each top-level key so the generated
    # .py (a build artifact, never hand-edited) stays navigable.
    for key, comment in _seed_section_comments(seed_data).items():
        py_data = py_data.replace('\n  "%s":' % key,
                                  '\n\n  %s\n  "%s":' % (comment, key), 1)

    lines = [
        '"""Seed data embedded as Python module for Vercel compatibility.',
        '',
        'AUTO-GENERATED by pages/seed_sync.py — DO NOT EDIT BY HAND.',
        'Source of truth: seed_data.json (committed to the repo).',
        'Regenerate with:  python -m pages.seed_sync --json',
        '(build.sh runs this on every Vercel build, so this .py is a build',
        ' artifact and is git-ignored — it is never committed.)',
        '"""',
        '',
        'SEED_DATA = ' + py_data,
        '',
    ]
    with open(py_path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines))

    return (os.path.join(base_dir, 'seed_data.json') if write_json else None), py_path


def _seed_section_comments(seed_data):
    """Human-readable section banners inserted into the generated .py."""
    products = seed_data.get('products', [])
    projects = seed_data.get('projects', [])
    cards = seed_data.get('productspagecards', [])
    siteconfig = seed_data.get('siteconfig', {})
    news = seed_data.get('news', [])
    return {
        'products': '# ── products (%d items): Product records' % len(products),
        'projects': '# ── projects (%d items): Project / case-study records' % len(projects),
        'siteconfig': '# ── siteconfig: single SiteConfig dict (%d keys)' % len(siteconfig),
        'productspagecards': '# ── productspagecards (%d items): homepage product cards' % len(cards),
        'news': '# ── news (%d items): NewsArticle records' % len(news),
    }


#: Integer flavours that must survive serialization as numbers (not strings).
_INTEGER_FIELD_TYPES = frozenset({
    'AutoField', 'BigAutoField', 'SmallAutoField',
    'IntegerField', 'BigIntegerField', 'SmallIntegerField',
    'PositiveIntegerField', 'PositiveSmallIntegerField',
    'PositiveBigIntegerField',
})


def _siteconfig_to_dict(model=None):
    """Serialize SiteConfig to a plain dict for seed JSON.

    Image fields (hero_background, logo, og_image) are resolved to their
    static/ path strings. All other fields keep their **Python type**:
    booleans stay ``True``/``False``, integers stay ``0``/``1``, floats stay
    numbers. Only ``None`` becomes ``''``.

    🔴 旧实现一律 ``str(val) if val else ''``，把 ``False`` / ``0`` 压成了
    空串 —— JSON 里读回来无法区分「关」与「未设置」。SiteConfig 目前全是文本
    字段（碰不到这条），但这是新增 BooleanField/IntegerField 之前的前置修复：
    否则第一次加开关字段，admin 里关掉开关就会在构建产物里变成空串。
    ``DecimalField`` 是唯一例外：JSON 没有 Decimal 类型，用 ``str(val)`` 保留
    精确数值（``Decimal('0')`` 是 falsy，旧实现同样会把它吃成空串）。

    ``model`` is keyword-only in practice: tests pass a throwaway model with
    Boolean/Integer fields to prove the type handling end-to-end.
    """
    from pages.models import SiteConfig

    model = model or SiteConfig
    cfg = model.objects.first()
    if not cfg:
        return {}

    data = {}

    for field in model._meta.get_fields():
        if not hasattr(field, 'attname') or field.attname.endswith('_ptr_id'):
            continue
        name = field.attname if hasattr(field, 'attname') else field.name
        if name in ('id', 'pk'):
            continue

        val = getattr(cfg, name, None)

        if isinstance(field, models.ImageField):
            path = _resolve_static_path(
                getattr(val, 'name', '') if hasattr(val, 'name') else str(val or ''),
                name,
                'site',
                field_name=name,
            )
            data[name] = path
        elif isinstance(field, models.ForeignKey):
            continue
        elif val is None:
            data[name] = ''
        else:
            internal_type = field.get_internal_type()
            if internal_type == 'BooleanField':
                data[name] = bool(val)
            elif internal_type in _INTEGER_FIELD_TYPES:
                data[name] = int(val)
            elif internal_type == 'FloatField':
                data[name] = float(val)
            elif internal_type == 'DecimalField':
                data[name] = str(val)
            else:
                data[name] = str(val) if val else ''

    return data


def _seed_base_dir():
    """Resolve the directory that holds ``seed_data.json`` / ``pages/``."""
    try:
        from django.conf import settings
        return str(settings.BASE_DIR)
    except Exception:
        return os.getcwd()


def _admin_expressible_langs():
    """Language codes the admin TranslationsWidget can round-trip.

    ``pages.admin.widgets.TranslationsWidget.value_from_datadict`` rebuilds the
    whole translations dict from per-language textareas and skips English (the
    source language) entirely — an ``en`` block can therefore never survive an
    admin save *in the database*. See ``_merge_translations``.
    """
    try:
        from django.conf import settings
        return {code for code, _ in getattr(settings, 'LANGUAGES', [])
                if code != 'en'}
    except Exception:
        return {'fr', 'es', 'de', 'ru', 'ar'}


def _merge_translations(existing, incoming):
    """Merge the seed file's translations with a fresh DB export.

    根因（2026-10-18）：c54976f 把 24 条手写 ``translations.en.
    seo_description`` 覆盖写进 seed_data.json（tests_seo_b4 钉住它们存在），
    但 DB 里从来没有 en 块 —— admin 的 TranslationsWidget 只重建
    fr/es/de/ru/ar，en 不在其中。导出此前是全量覆写，于是后台任何一次保存都会
    把这 24 条覆盖从 seed 里抹掉；下一次 Vercel 构建后，线上元描述全部回退
    通用公式文案 —— 而且是静默的。

    Semantics:
      * admin-expressible languages (fr/es/de/ru/ar): the DB block wins
        outright — including *absence*. Clearing a language textarea in the
        admin must delete that translation from the seed, never resurrect the
        previous one.
      * every other language block (today: ``en``): only the seed file can
        hold it, so the existing seed block is preserved verbatim.
    """
    if not isinstance(existing, dict) or not existing:
        return incoming if isinstance(incoming, dict) else {}
    if not isinstance(incoming, dict):
        incoming = {}
    merged = dict(incoming)
    expressible = _admin_expressible_langs()
    for lang, block in existing.items():
        if lang not in expressible:
            merged[lang] = block
    return merged


def _read_existing_seed_translations(base_dir):
    """Index the current seed file's translations by ``(section, slug)``.

    Returns ``{}`` when no seed file exists yet (first run — nothing to
    preserve) and ``None`` when the file exists but cannot be parsed. The
    caller must treat ``None`` as "refuse to export": blindly overwriting a
    corrupt seed with a DB dump destroys content only the seed holds.
    """
    json_path = os.path.join(base_dir, 'seed_data.json')
    if not os.path.isfile(json_path):
        return {}
    try:
        with open(json_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except Exception:
        return None
    index = {}
    for section in ('products', 'projects', 'news'):
        for item in data.get(section) or []:
            if isinstance(item, dict) and item.get('slug'):
                index[(section, item['slug'])] = item.get('translations')
    return index


def sync_seed_from_db():
    """Full DB → seed sync. Reads all products + projects + siteconfig from DB,
    resolves image paths against static/, writes both JSON and Python.

    This is the authoritative sync — called from Django admin hooks.
    Returns True on success, False on failure.
    """
    try:
        from pages.models import Product, Project, NewsArticle
        from pages.cards import ProductsPageCard

        products = [
            _product_to_dict(p)
            for p in Product.objects.all().order_by('order', 'pk')
        ]
        projects = [
            _project_to_dict(p)
            for p in Project.objects.all().order_by('order', 'pk')
        ]

        siteconfig = _siteconfig_to_dict()

        cards = []
        for card in ProductsPageCard.objects.all().order_by('order', 'pk'):
            img_path = ''
            if card.image and getattr(card.image, 'name', ''):
                img_path = _resolve_static_path(
                    card.image.name, 'products_page', 'products_page',
                    field_name='image',
                )
            cards.append({
                'title': card.title,
                'subtitle': card.subtitle or '',
                'image': img_path,
                'slug': card.slug or '',
                'link_url': card.link_url,
                'order': card.order,
                'is_active': card.is_active,
            })

        # News articles (B3): serialize all of them so the production seed JSON
        # carries the full news dataset; the production view filters is_published.
        news = [
            _news_to_dict(a)
            for a in NewsArticle.objects.all().order_by('-published_at')
        ]

        seed_data = {
            'products': products,
            'projects': projects,
            'siteconfig': siteconfig,
            'productspagecards': cards,
            'news': news,
        }

        # 导出前与即将被覆写的 seed_data.json 合并 translations：admin 表达
        # 不了的语言块（今天就是手写 en SEO 覆盖）只存在于 seed 文件里，全量
        # 覆写会把它们静默删掉。详见 _merge_translations。
        base_dir = _seed_base_dir()
        existing_translations = _read_existing_seed_translations(base_dir)
        if existing_translations is None:
            logger.error(
                'Refusing to export seed: %s exists but is unreadable — '
                'overwriting it would destroy content only the seed holds '
                '(e.g. handwritten translations.en SEO overrides).',
                os.path.join(base_dir, 'seed_data.json'))
            return False
        if existing_translations:
            for section in ('products', 'projects', 'news'):
                for item in seed_data[section]:
                    previous = existing_translations.get(
                        (section, item.get('slug')))
                    if isinstance(previous, dict):
                        item['translations'] = _merge_translations(
                            previous, item.get('translations') or {})

        json_path, py_path = _write_seed_files(seed_data, base_dir=base_dir)

        product_count = len(products)
        project_count = len(projects)
        news_count = len(news)
        gallery_count = sum(len(p['gallery']) for p in products)
        print(f'[seed_sync] DB → seed: {product_count} products ({gallery_count} gallery images), {project_count} projects, {news_count} news')
        return True
    except Exception as e:
        logger.error(f'Failed to sync seed from DB: {e}', exc_info=True)
        return False


def _discover_project_cover(slug, seed_image='', base_dir=None):
    """Find a REPLACEMENT cover for a project whose recorded path is broken.

    A6 note — do NOT merge this with ``pages.views.utils._find_project_cover_path``.
    The two are deliberately different contracts and (verified) disagree on 9 of
    the 22 seeded projects:

    * ``views.utils._find_project_cover_path`` resolves the cover to **display**,
      so it honours the author's recorded file first (exact hash-cleaned match,
      then a cover/main/01/1/hero prefix heuristic, then first available).
    * this function **repairs** a path that no longer exists on disk, so it
      ignores the recorded name and simply takes the first available image.

    ``sync_seed_from_json`` calls it only when the recorded path is missing, so a
    well-maintained static tree never invokes it. Merging the two would either
    make the display path ignore the author's choice, or make the repair path
    retry a file known to be broken — both are content changes, not refactors.

    Priority:
    1. Per-slug directory (first image, excluding old/new comparison shots)
    2. images/processed/ fallback for known legacy placeholders
    3. Gallery directory match by slug token
    4. The original ``seed_image``, unchanged (last resort)
    """
    def _list_dir(rel_dir):
        rel_dir = rel_dir.replace('\\', '/')
        full_dir = None
        # Check in each static dir
        if base_dir:
            for sub in ['static', 'staticfiles', 'public/static']:
                d = os.path.join(base_dir, sub, rel_dir)
                if os.path.isdir(d):
                    full_dir = d
                    break
        if not full_dir:
            return []
        try:
            return [f for f in os.listdir(full_dir)
                    if f.lower().endswith(('.webp', '.jpg', '.jpeg', '.png', '.gif'))]
        except OSError:
            return []

    slug_dir = f'images/projects/{slug}'
    slug_files = _list_dir(slug_dir)
    exclude = {'old-hid-lighting.webp', 'new-led-lighting.webp'}

    if slug_files:
        slug_files_sorted = sorted(slug_files)
        # Skip excluded files, pick first valid image
        for f in slug_files_sorted:
            if f.lower() not in exclude:
                return f'{slug_dir}/{f}'

    # Legacy processed/ fallback
    name = os.path.basename(seed_image) if seed_image else ''
    if name in ('footballfield.webp', 'Baseball.webp', 'basketball.webp', 'soccerfield.webp'):
        processed = f'images/processed/{name}'
        if _static_file_exists(processed, base_dir):
            return processed

    # Gallery directory fallback
    gallery_files = _list_dir('images/projects/gallery')
    if gallery_files:
        slug_tokens = set(slug.replace('-', ' ').lower().split())
        for f in sorted(gallery_files):
            f_lower = f.lower()
            if any(tok in f_lower for tok in slug_tokens if len(tok) > 3):
                return f'images/projects/gallery/{f}'

    return seed_image  # keep original as last resort


def sync_seed_from_json(base_dir=None, repair=False):
    """JSON → Python sync. Reads seed_data.json, writes pages/seed_data.py.

    Used by build.sh on Vercel where there's no DB. Also validates image paths
    and prints warnings for missing files.

    ``repair`` (CLI ``--repair``) is the only way to rewrite content: it
    auto-discovers PDF files for projects with an empty ``pdf_url`` and fixes
    project cover paths that no longer resolve. Without it this function is
    read-only with respect to content — the default Vercel build must not
    silently change what the committed seed says.

    ``seed_data.json`` is never written in this mode (it is the source of
    truth); repairs only affect the generated ``pages/seed_data.py``.
    Returns True on success, False on failure.
    """
    if base_dir is None:
        base_dir = os.getcwd()

    json_path = os.path.join(base_dir, 'seed_data.json')
    if not os.path.isfile(json_path):
        print(f'[seed_sync] ERROR: {json_path} not found')
        return False

    try:
        with open(json_path, 'r', encoding='utf-8') as f:
            seed_data = json.load(f)
    except Exception as e:
        print(f'[seed_sync] ERROR reading JSON: {e}')
        return False

    pdf_discovered = 0
    covers_fixed = 0
    if repair:
        # Auto-discover PDF files for projects with empty pdf_url
        for p in seed_data.get('projects', []):
            if not p.get('pdf_url', ''):
                slug = p.get('slug', '')
                auto_name = slug.replace('-', '_') + '.pdf'
                candidate = f'files/{auto_name}'
                if _static_file_exists(candidate, base_dir):
                    p['pdf_url'] = candidate
                    pdf_discovered += 1

        # Auto-fix project cover paths that don't resolve
        for p in seed_data.get('projects', []):
            current = p.get('image', '')
            if current and not _static_file_exists(current, base_dir):
                slug = p.get('slug', '')
                new_path = _discover_project_cover(slug, current, base_dir)
                if new_path and new_path != current and _static_file_exists(new_path, base_dir):
                    p['image'] = new_path
                    covers_fixed += 1

    # Validate image + PDF paths (informational)
    missing = []
    for p in seed_data.get('products', []):
        for field in ['image', 'banner_image', 'dimension_image', 'beam_angle_image', 'ordering_image', 'cert_image']:
            val = p.get(field, '')
            if val and not _static_file_exists(val, base_dir):
                missing.append(f"  product {p['slug']}.{field}: {val}")
        for g in p.get('gallery', []):
            if g and not _static_file_exists(g, base_dir):
                missing.append(f"  product {p['slug']} gallery: {g}")

    for p in seed_data.get('projects', []):
        if p.get('image') and not _static_file_exists(p['image'], base_dir):
            missing.append(f"  project {p['slug']}.image: {p['image']}")
        for g in p.get('gallery', []):
            if g and not _static_file_exists(g, base_dir):
                missing.append(f"  project {p['slug']} gallery: {g}")
        if p.get('pdf_url') and not _static_file_exists(p['pdf_url'], base_dir):
            missing.append(f"  project {p['slug']}.pdf_url: {p['pdf_url']}")

    for n in seed_data.get('news', []):
        if n.get('image') and not _static_file_exists(n['image'], base_dir):
            missing.append(f"  news {n['slug']}.image: {n['image']}")
        for g in n.get('images', []):
            if g.get('image') and not _static_file_exists(g['image'], base_dir):
                missing.append(f"  news {n['slug']} images: {g['image']}")

    if missing:
        print(f'[seed_sync] WARNING: {len(missing)} path(s) not found in static/:')
        for m in missing[:20]:
            print(m)
        if len(missing) > 20:
            print(f'  ... and {len(missing) - 20} more')

    if pdf_discovered:
        print(f'[seed_sync] Auto-discovered {pdf_discovered} PDF file(s) for projects')
    if covers_fixed:
        print(f'[seed_sync] Fixed {covers_fixed} project cover image path(s)')

    # JSON mode: seed_data.json is the source of truth — only regenerate the
    # embedded .py module, do NOT write back to the JSON.
    _write_seed_files(seed_data, base_dir, write_json=False)

    product_count = len(seed_data.get('products', []))
    project_count = len(seed_data.get('projects', []))
    print(f'[seed_sync] JSON → seed: {product_count} products, {project_count} projects')
    return True


def main(argv=None):
    """CLI entry point. Both directions must be requested explicitly.

      python -m pages.seed_sync --json [--repair]
          JSON → pages/seed_data.py (the build step). ``--repair`` additionally
          rewrites broken project covers / fills missing ``pdf_url`` in memory.

      python -m pages.seed_sync --from-db
          DB → seed_data.json + pages/seed_data.py.

    No arguments is an error: the old default exported the DB over
    seed_data.json (and admin saves did it implicitly), which silently
    destroyed content that only the seed file holds.
    """
    import argparse
    parser = argparse.ArgumentParser(
        description='Generate seed artifacts explicitly (no default direction).')
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--json', action='store_true',
                      help='JSON mode: read seed_data.json, write pages/seed_data.py')
    mode.add_argument('--from-db', action='store_true',
                      help='DB mode: export the database into seed_data.json (+ .py)')
    parser.add_argument('--repair', action='store_true',
                        help='JSON mode only: rewrite broken project covers and fill pdf_url')
    args = parser.parse_args(argv)
    if args.repair and not args.json:
        parser.error('--repair is only valid together with --json')

    if args.json:
        ok = sync_seed_from_json(repair=args.repair)
        return 0 if ok else 1

    # DB mode: need Django setup
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'solarone.settings')
    import django
    django.setup()
    ok = sync_seed_from_db()
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
