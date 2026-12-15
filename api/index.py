import os
import sys
from urllib.parse import urlsplit

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'solarone.settings')

IS_VERCEL = os.environ.get('VERCEL', '') == '1'

if IS_VERCEL and 'DATABASE_URL' not in os.environ:
    os.environ['DATABASE_URL'] = 'sqlite:////tmp/db.sqlite3'

from django.core.wsgi import get_wsgi_application
from django.conf import settings

application = get_wsgi_application()

# --- cold-start schema bootstrap (Vercel /tmp ephemeral sqlite) ---------------
def _ensure_runtime_schema():
    """Create DB tables on a cold serverless start when the runtime DB is the
    ephemeral /tmp SQLite file.

    build.sh intentionally SKIPS migrate in the stateless seed path, so a fresh
    Vercel instance boots with an EMPTY /tmp SQLite. Every
    ``ContactMessage.objects.create()`` then raises OperationalError
    "no such table" and the visitor sees
    "Sorry, we could not save your message" (prod incident 2026-09-26).

    Running ``migrate`` here materialises all tables on cold start. This runs
    ONLY when ``IS_VERCEL`` is set and ``DATABASE_URL`` points at ``/tmp/`` (the
    ephemeral scenario), so it never touches a managed DB (Neon/Supabase).

    Fully defensive: any failure is logged to stderr and swallowed so it can
    NEVER take down the application. Returns ``True`` on success, ``False`` on
    failure. Exposed as a module-level function so it can be unit-tested
    directly without booting a real Vercel instance.
    """
    try:
        from django.core.management import call_command
        call_command('migrate', interactive=False, verbosity=0)
        sys.stderr.write('[index.py] runtime schema ensured (migrate) ok\n')
        return True
    except Exception as exc:  # never let bootstrap break the app
        sys.stderr.write(f'[index.py] runtime schema ensured (migrate) fail: {exc!r}\n')
        return False


try:
    # Guard: only the Vercel ephemeral /tmp SQLite case lacks tables at runtime.
    if IS_VERCEL and '/tmp/' in os.environ.get('DATABASE_URL', ''):
        _ensure_runtime_schema()
except Exception as exc:  # belt-and-suspenders; _ensure_runtime_schema never raises
    sys.stderr.write(f'[index.py] cold-start schema bootstrap guard failed: {exc!r}\n')
sys.stderr.flush()

import whitenoise

STATIC_ROOT_VAL = str(settings.STATIC_ROOT)
_STATICFILES_DIRS = list(getattr(settings, 'STATICFILES_DIRS', []))

sys.stderr.write(f'[index.py] BASE_DIR={BASE_DIR}\n')
sys.stderr.write(f'[index.py] STATIC_ROOT={STATIC_ROOT_VAL} exists={os.path.isdir(STATIC_ROOT_VAL)}\n')
if os.path.isdir(STATIC_ROOT_VAL):
    _sr_files = sum(len(f) for _, _, f in os.walk(STATIC_ROOT_VAL))
    sys.stderr.write(f'[index.py] STATIC_ROOT file count={_sr_files}\n')
for _i, d in enumerate(_STATICFILES_DIRS):
    _d = str(d)
    sys.stderr.write(f'[index.py] STATICFILES_DIRS[{_i}]={_d} exists={os.path.isdir(_d)}\n')
    if os.path.isdir(_d):
        _sf_files = sum(len(f) for _, _, f in os.walk(_d))
        sys.stderr.write(f'[index.py]   file count={_sf_files}\n')
sys.stderr.flush()

_roots = []
if os.path.isdir(STATIC_ROOT_VAL):
    _roots.append(STATIC_ROOT_VAL)
for d in _STATICFILES_DIRS:
    _d = str(d)
    if os.path.isdir(_d) and _d not in _roots:
        _roots.append(_d)

if _roots:
    _primary = _roots[0]
    try:
        application = whitenoise.WhiteNoise(
            application, root=_primary, autorefresh=False, prefix='/static/',
            use_finders=False,
        )
    except TypeError:
        application = whitenoise.WhiteNoise(
            application, root=_primary, autorefresh=False, prefix='/static/',
        )
    for _extra in _roots[1:]:
        try:
            application.add_files(_extra, prefix='/static/')
        except Exception as exc:
            sys.stderr.write(f'[whitenoise] WARN skip add_files {_extra}: {exc}\n')
else:
    try:
        application = whitenoise.WhiteNoise(
            application, autorefresh=False, prefix='/static/', use_finders=False,
        )
    except TypeError:
        application = whitenoise.WhiteNoise(
            application, autorefresh=False, prefix='/static/',
        )

_media_root = str(settings.MEDIA_ROOT)
if os.path.isdir(_media_root):
    try:
        application.add_files(_media_root, prefix='/media/')
    except Exception as exc:
        sys.stderr.write(f'[whitenoise] WARN add_files media {_media_root}: {exc}\n')

_file_count = len(getattr(application, 'files', {}))
sys.stderr.write(f'[whitenoise] ready with {_file_count} static/media files, roots={_roots}\n')
_sample_keys = list(getattr(application, 'files', {}).keys())[:10]
sys.stderr.write(f'[whitenoise] sample keys: {_sample_keys}\n')

# --- cold-start static probe (v1.10.47) ---------------------------------------
# 旧实现硬编码两条路径去 `in application.files` 里查，结果在**健康**部署上每次
# 冷启动都稳定打印 found=False —— 一条指向早已不存在的 legacy 目录（那批图只活在
# 陈旧的 collectstatic 快照里），另一条漏了产品目录这一层（真实文件在
# images/products/<model>/ 下）。永远红的探针比没有探针更糟：读日志的人会学会
# 忽略它，真出事时这一行也提供不了信息。
# 现在改为从**运行期真实的** WhiteNoise 文件表里按类别取样，资源再改名/搬目录也
# 不会静默失效；只有文件表真的空了才告警（那才是真故障）。
_STATIC_PROBE_PREFIXES = ('/static/css/', '/static/images/')
# WhiteNoise 的 files 表里还有预压缩变体（.gz/.br），它们不是浏览器直接请求的
# URL —— 取样时跳过，免得日志里出现一条看着像坏掉的 `base.css.gz`。
_PROBE_SKIP_SUFFIXES = ('.gz', '.br')


def _probe_static_files(files):
    """从 WhiteNoise 的 ``files`` 表里每个类别取一个**真实存在**的 key。

    返回值只会是 ``files`` 里真有的 key —— 绝不回退到任何硬编码路径。
    空列表意味着文件表本身是空的（/static/* 会全 404，这是真故障）。
    """
    keys = sorted(
        key for key in (files or ()) if not key.endswith(_PROBE_SKIP_SUFFIXES))
    probes = []
    for prefix in _STATIC_PROBE_PREFIXES:
        pick = next((k for k in keys if k.startswith(prefix)), None)
        if pick is not None and pick not in probes:
            probes.append(pick)
    return probes


_wn_files = getattr(application, 'files', {})
_probes = _probe_static_files(_wn_files)
sys.stderr.write(f'[whitenoise] probe sample ({len(_probes)}): {_probes}\n')
_missing_probe_classes = [
    pref for pref in _STATIC_PROBE_PREFIXES
    if not any(key.startswith(pref) for key in _probes)
]
if _missing_probe_classes:
    sys.stderr.write(
        f'[whitenoise] WARNING: no files under {_missing_probe_classes} in the '
        'WhiteNoise map — those /static/ URLs will 404.\n'
    )
sys.stderr.flush()

# --- static storage self-check -------------------------------------------------
# Content-hashed static URLs need the manifest at request time. If it is missing,
# {% static %} raises and EVERY page becomes a 500 (incident 2026-09-12). Log the
# decisive facts on cold start so a future failure is diagnosable in one glance.
try:
    from django.contrib.staticfiles.storage import staticfiles_storage

    sys.stderr.write(f'[index.py] static storage = {type(staticfiles_storage).__name__}\n')
    try:
        from pages.storage import bundled_hashed_files
        _bundled = bundled_hashed_files()
        sys.stderr.write(f'[index.py] bundled manifest entries = {len(_bundled)}\n')
        if not _bundled:
            sys.stderr.write(
                '[index.py] WARNING: bundled manifest is empty — static URLs will be '
                'un-hashed. Check that build.sh ran pages.static_index.\n'
            )
    except Exception as exc:
        sys.stderr.write(f'[index.py] bundled manifest check skipped: {exc!r}\n')
    for _probe in ('css/base.css', 'images/hero-main-1.webp'):
        try:
            sys.stderr.write(f'[index.py] static("{_probe}") -> {staticfiles_storage.url(_probe)}\n')
        except Exception as exc:
            sys.stderr.write(f'[index.py] static("{_probe}") FAILED: {exc!r}\n')
except Exception as exc:  # never let diagnostics break the app
    sys.stderr.write(f'[index.py] static self-check failed: {exc!r}\n')

# --- contact-form persistence self-check --------------------------------------
# On Vercel the contact form stores submissions in the ephemeral /tmp SQLite DB
# (lost on redeploy). The only durable channel is email, gated by CONTACT_NOTIFY_EMAIL
# + SMTP. If neither is configured, submissions are silently lost (incident 2026-09-13).
try:
    _notify = getattr(settings, 'CONTACT_NOTIFY_EMAIL', '')
    _email_backend = getattr(settings, 'EMAIL_BACKEND', '')
    _db_url = os.environ.get('DATABASE_URL', '')
    _ephemeral = '/tmp/' in _db_url
    # Never log the URL itself: a Neon/Supabase URL carries user:password.
    # Log only scheme + host + database name, which is enough to tell
    # "ephemeral /tmp sqlite" from "persistent managed Postgres" in the logs.
    if not _db_url:
        _db_target = 'unset'
    else:
        try:
            _db_parts = urlsplit(_db_url)
            _db_host = _db_parts.hostname or 'local'
            _db_name = (_db_parts.path or '').rstrip('/').rsplit('/', 1)[-1] or '?'
            _db_target = '%s://%s/%s' % (_db_parts.scheme or '?', _db_host, _db_name)
        except ValueError:
            _db_target = 'unparseable'
    sys.stderr.write(f'[index.py] contact notify_email set = {bool(_notify)}\n')
    sys.stderr.write(f'[index.py] email backend = {_email_backend}\n')
    sys.stderr.write(f'[index.py] DB ephemeral(/tmp) = {_ephemeral} (target={_db_target})\n')
    if getattr(settings, 'IS_VERCEL', False) and not _notify:
        sys.stderr.write(
            '[index.py] WARNING: contact form has NO durable delivery on Vercel '
            '(notify_email empty, DB ephemeral). Submissions will be LOST. '
            'Set CONTACT_NOTIFY_EMAIL + EMAIL_HOST_USER/PASSWORD, or point DATABASE_URL at Neon/Supabase.\n'
        )
except Exception as exc:  # never let diagnostics break the app
    sys.stderr.write(f'[index.py] contact self-check failed: {exc!r}\n')
sys.stderr.flush()