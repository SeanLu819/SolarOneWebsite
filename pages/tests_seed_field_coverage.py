"""N-50: every model scalar field must survive into the committed seed.

The seed JSON is the single production content source (Vercel never touches
the database).  Product/Project/NewsArticle serializers in ``seed_sync`` are
hand-written dicts, so adding a model field and forgetting to export it yields
a field that looks fine locally (DB path) but is silently absent on production.
This guard turns that class of bug into a CI failure.

SiteConfig is serialized by reflection, so it is covered by construction.
"""
from unittest import mock

from django.db import models
from django.test import SimpleTestCase

from pages.models import NewsArticle, Product, Project
from pages.seed_sync import _news_to_dict, _product_to_dict, _project_to_dict


class SeedFieldCoverageTests(SimpleTestCase):
    """Model scalar fields ⊆ seed serializer output keys."""

    # Fields intentionally not exported verbatim:
    # - created_at/updated_at: timestamps, not content
    # - pdf_file/pdf_static: merged into the derived ``pdf_url``
    # - cover_image: FK used only to resolve ``image``
    IGNORED = frozenset({
        'created_at', 'updated_at', 'pdf_file', 'pdf_static', 'cover_image',
    })

    @staticmethod
    def _scalar_fields(model):
        return {
            f.name for f in model._meta.get_fields()
            if not f.auto_created and not f.is_relation
            and not isinstance(f, models.AutoField)
            and f.name not in ('id', 'pk')
        }

    def _assert_covered(self, model, serializer, patch_m2m=()):
        """Serialize a minimal unsaved instance; check field coverage."""
        obj = model()
        patches = {name: mock.PropertyMock(return_value=mock.Mock(
            all=mock.Mock(return_value=[]))) for name in patch_m2m}
        if patches:
            with mock.patch.multiple(model, **patches):
                exported = set(serializer(obj).keys())
        else:
            exported = set(serializer(obj).keys())
        missing = self._scalar_fields(model) - self.IGNORED - exported
        self.assertEqual(
            missing, set(),
            f'{model.__name__}: model fields missing from seed export -> {sorted(missing)}')

    def test_product_fields_all_exported(self):
        self._assert_covered(Product, _product_to_dict, patch_m2m=('application_cases',))

    def test_project_fields_all_exported(self):
        self._assert_covered(Project, _project_to_dict, patch_m2m=('related_products',))

    def test_news_fields_all_exported(self):
        # News gallery uses try/except on unsaved instances; no M2M patch needed.
        self._assert_covered(NewsArticle, _news_to_dict)
