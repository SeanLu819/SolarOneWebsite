from django.contrib import admin
from django.urls import path, include, re_path
from django.conf import settings
from django.conf.urls.static import static
from django.conf.urls.i18n import i18n_patterns
from django.views.static import serve
from pages.admin import admin_translate

urlpatterns = i18n_patterns(
    path('admin/translate/', admin_translate, name='admin_translate'),
    path('admin/', admin.site.urls),
    path('', include('pages.urls')),
    prefix_default_language=False,
)

# Media is served by Django **only in development** (v1.10.48).
# In production MEDIA_ROOT is `<BASE_DIR>/static/media` and vercel.json excludes
# `static/**` from the function bundle, so this route could never serve a real
# file there — it only added a `serve()` entry to every URL-resolution walk
# (and every 404 still ended as a 404). Keeping it under DEBUG also means the
# shadow `static/media/` fallback stops disguising "file missing from the
# deploy" as "served by Django".
if settings.DEBUG:
    import os
    _media_roots = [str(settings.MEDIA_ROOT)]
    _shadow = os.path.join(str(settings.BASE_DIR), 'static', 'media')
    if _shadow not in _media_roots:
        _media_roots.append(_shadow)
    for _mr in _media_roots:
        if os.path.isdir(_mr):
            urlpatterns += [
                re_path(r'^media/(?P<path>.*)$', serve, {'document_root': _mr}),
            ]
            break

    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)