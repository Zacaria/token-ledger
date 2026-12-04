import os
import unittest

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "ledger.settings")
django.setup()


class HistoryTests(unittest.TestCase):
    def test_seed_filters_and_selects_cheapest_variant(self):
        from shared.history import seed_points

        rows = [
            {
                "period": "2026-10-04",
                "provider": "DeepInfra",
                "variant": "",
                "input_last": 1,
                "output_last": 2,
            },
            {
                "period": "2026-10-04",
                "provider": "DeepInfra",
                "variant": "",
                "input_last": 0.5,
                "output_last": 1,
            },
            {
                "period": "2026-10-04",
                "provider": "DeepInfra",
                "variant": "flex",
                "input_last": 0,
                "output_last": 0,
            },
        ]
        points = seed_points("model", "DeepInfra", {"history": rows})
        self.assertEqual(len(points), 1)
        self.assertEqual((points[0].input, points[0].output), (0.5, 1))


class SharedRouterTests(unittest.TestCase):
    def test_isolates_shared_app(self):
        from ledger.models import Quote
        from ledger.routers import SharedRouter
        from shared.models import PricePoint

        router = SharedRouter()
        self.assertEqual(router.db_for_read(PricePoint), "shared")
        self.assertEqual(router.db_for_write(PricePoint), "shared")
        self.assertEqual(router.db_for_read(Quote), "default")
        self.assertTrue(router.allow_migrate("shared", "shared"))
        self.assertFalse(router.allow_migrate("default", "shared"))
        self.assertFalse(router.allow_migrate("shared", "ledger"))


class SharedMigrationGuardTests(unittest.TestCase):
    def test_shared_migrations_are_linear_and_safe(self):
        import importlib
        from pathlib import Path

        from django.db import migrations, models

        root = Path(__file__).resolve().parents[1] / "shared" / "migrations"
        parents = set()
        names = {path.stem for path in root.glob("[0-9]*.py")}
        roots = 0
        for path in sorted(root.glob("[0-9]*.py")):
            module = importlib.import_module(f"shared.migrations.{path.stem}")
            migration = module.Migration
            dependencies = [name for app, name in migration.dependencies if app == "shared"]
            self.assertLessEqual(len(dependencies), 1, path.name)
            if not dependencies:
                roots += 1
            if dependencies:
                self.assertIn(dependencies[0], names, path.name)
                self.assertNotIn(dependencies[0], parents, path.name)
                parents.add(dependencies[0])
            for operation in migration.operations:
                if isinstance(operation, migrations.AddField):
                    self.assertTrue(
                        operation.field.null
                        or operation.field.db_default is not models.NOT_PROVIDED,
                        path.name,
                    )
                if isinstance(
                    operation,
                    (
                        migrations.RemoveField,
                        migrations.DeleteModel,
                        migrations.RenameField,
                        migrations.RenameModel,
                        migrations.AlterField,
                        migrations.RunSQL,
                    ),
                ):
                    self.assertTrue(getattr(module, "CONTRACT", ""), path.name)
                if isinstance(operation, migrations.RunPython):
                    self.assertIsNotNone(operation.reverse_code, path.name)
        self.assertEqual(roots, 1)
