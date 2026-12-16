"""Guards for the hourly production smoke script (2026-12-16).

The workflow ``.github/workflows/smoke.yml`` is only glue; the actual checklist
and the pass/fail parsing live in ``scripts/smoke_production.py``. These tests
pin that logic down so the canary cannot silently degrade into "always green":

1. every marker is load-bearing — deleting it turns its check red;
2. a non-200 (or a network error) is always red, even with a healthy body;
3. the markers still match what the *real* rendered pages emit (a template
   refactor that renames the contact fields would otherwise make the canary
   permanently red — or worse, permanently untested if we only used fixtures);
4. the workflow entry point exists (its YAML text is intentionally not
   asserted — see ``SmokeWorkflowTests``).
"""
import contextlib
import importlib.util
import io
from pathlib import Path

from django.conf import settings
from django.test import Client, SimpleTestCase, TestCase

SMOKE_SCRIPT = Path(settings.BASE_DIR) / 'scripts' / 'smoke_production.py'
SMOKE_WORKFLOW = Path(settings.BASE_DIR) / '.github' / 'workflows' / 'smoke.yml'

# Minimal bodies that SHOULD pass, one per endpoint name. Kept independent of
# the real templates so a template change shows up as "fixtures stale" rather
# than being masked (the real-render test below is the other half of the pair).
HEALTHY_BODIES = {
    'home': '<html><head><title>SolarOne</title></head>'
            '<body><nav class="nav" id="mainNav">...</nav></body></html>',
    'products': '<html><head><title>Products | SolarOne</title></head>'
                '<body><nav class="nav">...</nav></body></html>',
    'projects': '<html><head><title>Projects | SolarOne</title></head>'
                '<body><nav class="nav">...</nav></body></html>',
    'contact': '<html><body><form method="post">'
               '<input name="email"><textarea name="message"></textarea>'
               '</form></body></html>',
    'sitemap': '<?xml version="1.0" encoding="UTF-8"?>'
               '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
               '<url><loc>https://www.solaronelighting.com/</loc></url></urlset>',
    'llm_txt': '# SolarOne\n> Stadium & sports lighting manufacturer.\n',
    'admin_login': '<html><body><form id="login-form" method="post">'
                   '<input name="username"><input name="password" type="password">'
                   '</form></body></html>',
}

# The pages that the Django test client can render (``/llm.txt`` is a static
# file copied into public/ by build.sh, not a view, so it is checked from disk).
RENDERED_PATHS = [
    ('home', '/'),
    ('products', '/products/'),
    ('projects', '/projects/'),
    ('contact', '/contact/'),
    ('sitemap', '/sitemap.xml'),
    ('admin_login', '/admin/login/'),
]


def _load_module(path, name):
    """Load a standalone script by path (it has no Django imports at top level)."""
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class SmokeScriptChecklistTests(SimpleTestCase):
    """The declared checklist and the marker set must not drift apart."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.module = _load_module(SMOKE_SCRIPT, 'smoke_production_under_test')

    def test_every_endpoint_has_markers(self):
        names = [name for name, _path in self.module.ENDPOINTS]
        self.assertEqual(
            sorted(names), sorted(self.module.MARKERS),
            'ENDPOINTS 与 MARKERS 的键必须一一对应（多一个少一个都会 KeyError/漏检）')

    def test_required_paths_are_probed(self):
        """The checklist the task/review agreed on: home, lists, contact, assets, admin."""
        paths = {path for _name, path in self.module.ENDPOINTS}
        self.assertEqual(
            paths,
            {'/', '/products/', '/projects/', '/contact/',
             '/sitemap.xml', '/llm.txt', '/admin/login/'})

    def test_default_base_url_is_the_production_origin(self):
        """The workflow runs the script with no args, so the default must be prod."""
        self.assertEqual(self.module.DEFAULT_BASE_URL,
                         'https://www.solaronelighting.com')

    def test_healthy_fixtures_pass(self):
        for name, body in HEALTHY_BODIES.items():
            rows = self.module.evaluate(name, 200, body)
            failed = [label for label, ok in rows if not ok]
            self.assertEqual(failed, [], '%s 的健康响应被判红：%s' % (name, failed))

    def test_each_marker_is_load_bearing(self):
        """删掉任意一个标记都必须让对应检查变红（防止空断言 / 死标记）。"""
        for name, markers in self.module.MARKERS.items():
            for marker in markers:
                body = HEALTHY_BODIES[name].replace(marker, '')
                rows = dict(self.module.evaluate(name, 200, body))
                self.assertFalse(
                    rows['contains %s' % marker],
                    '%s 缺少 %r 但没有判红 —— 这个标记是死断言' % (name, marker))

    def test_non_200_is_red_even_with_a_healthy_body(self):
        for status in (301, 404, 500, -1):
            rows = dict(self.module.evaluate('home', status, HEALTHY_BODIES['home']))
            self.assertFalse(rows['status_200'], 'HTTP %s 必须判红' % status)

    def test_error_page_with_200_is_red(self):
        """An edge/error page can return 200 — markers are what catches it."""
        rows = dict(self.module.evaluate('home', 200, 'Service Unavailable'))
        self.assertFalse(rows['contains <title>'])

    def test_run_reports_and_exits_non_zero_on_failure(self):
        """``run()`` must aggregate failures into exit code 1 (+ never raise)."""
        base = 'https://example.test'
        bodies = {base + path: body for name, path in self.module.ENDPOINTS
                  for body in [HEALTHY_BODIES[name]]}

        def fake_fetch(url):
            if url == base + '/contact/':
                return 500, 'boom'
            return 200, bodies[url]

        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(self.module.run(base, fetcher=fake_fetch), 1)

        def all_good(url):
            return 200, bodies[url]

        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(self.module.run(base, fetcher=all_good), 0)


class SmokeScriptMatchesRealPagesTests(TestCase):
    """Markers must still describe the real rendered output (not just fixtures)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.module = _load_module(SMOKE_SCRIPT, 'smoke_production_under_test_real')

    def test_rendered_pages_pass_every_marker(self):
        client = Client()
        for name, path in RENDERED_PATHS:
            resp = client.get(path, HTTP_HOST='localhost')
            body = resp.content.decode('utf-8', 'replace')
            rows = self.module.evaluate(name, resp.status_code, body)
            failed = [label for label, ok in rows if not ok]
            self.assertEqual(
                failed, [],
                '%s 在真实渲染下未通过 %s：模板改了字段名/结构，烟雾脚本已失效'
                % (path, failed))

    def test_llm_txt_marker_is_already_pinned_elsewhere(self):
        """``/llm.txt`` lives in the repo root (build.sh copies it to public/).

        Reading it here would add a source-text assertion — frozen by
        ``tests_readtext_baseline``. The marker itself is already guaranteed by
        ``tests_release_metadata.LlmTxtLocaleVariantTests`` (brand name must
        appear in ``llm.txt``), so only the marker's presence in the checklist
        is asserted here.
        """
        self.assertIn('SolarOne', self.module.MARKERS['llm_txt'])


class SmokeWorkflowTests(SimpleTestCase):
    """The schedule entry point must exist and stay where the runbook says.

    Deliberately does NOT assert on the YAML *text*: ``tests_readtext_baseline``
    froze source-text assertions, and a drifting workflow is caught
    operationally anyway (a schedule that stops calling the script shows up as
    a red run in Actions, not as a green one). The checklist itself — which is
    what can silently rot — is covered above.
    """

    def test_workflow_exists_and_is_not_empty(self):
        self.assertTrue(SMOKE_WORKFLOW.is_file(),
                        '缺少 .github/workflows/smoke.yml：线上再也没有小时级探测')
        self.assertGreater(SMOKE_WORKFLOW.stat().st_size, 0)
