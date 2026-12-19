"""N-44b: os must resolve at module level after the local-import dedupe."""
from django.test import SimpleTestCase

from pages.views import views_products as vp


class ProductImageHelperImportTests(SimpleTestCase):
    def test_ppc_image_helpers_call_os_without_a_local_import(self):
        # Both helpers call os.path.basename. With the two function-local
        # imports removed, a missing module-level import raises NameError.
        out = vp._dict_ppc_image({'image': 'images/products_page/probe.webp'})
        self.assertIsInstance(out, str)
        self.assertTrue(out)

        class _Field:
            name = 'images/products_page/probe.webp'

            @property
            def url(self):
                return '/media/images/products_page/probe.webp'

        class _Card:
            image = _Field()

        out2 = vp._resolve_ppc_image(_Card())
        self.assertIsInstance(out2, str)
        self.assertTrue(out2)
