import os
import subprocess
import sys
import unittest

import django
import psycopg
from django.db import connection, migrations
from django.db.migrations.loader import MigrationLoader

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "ledger.settings")
django.setup()


def command(*args, schema="ledger_tests", **extra):
    env = {**os.environ, "RELEASE_SCHEMA": schema, **extra}
    if "KEEP_SCHEMAS" not in extra:
        env.pop("KEEP_SCHEMAS", None)
    return subprocess.run([sys.executable, *args], env=env, capture_output=True, text=True)


def irreversible(operations):
    return [op for op in operations if not op.reversible]


class RetireTests(unittest.TestCase):
    password = "retire-test-password"

    def migrate(self, schema):
        result = command("migrate.py", schema=schema, RUNTIME_PASSWORD=self.password)
        self.assertEqual(result.returncode, 0, result.stderr)

    def exists(self, schema):
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1 FROM pg_namespace WHERE nspname = %s", [schema])
            schema_exists = bool(cursor.fetchone())
            cursor.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", [schema + "_web"])
            return schema_exists, bool(cursor.fetchone())

    def test_every_migration_is_reversible(self):
        for (app, name), migration in MigrationLoader(
            None, ignore_no_migrations=True
        ).disk_migrations.items():
            if app == "ledger":
                for op in irreversible(migration.operations):
                    self.fail(f"{name}: irreversible {op!r}")
        self.assertTrue(irreversible([migrations.RunPython(lambda a, s: None)]))
        self.assertTrue(irreversible([migrations.RunSQL("SELECT 1")]))
        self.assertFalse(
            irreversible(
                [migrations.RunPython(lambda a, s: None, reverse_code=migrations.RunPython.noop)]
            )
        )
        self.assertFalse(
            irreversible([migrations.RunSQL("SELECT 1", reverse_sql=migrations.RunSQL.noop)])
        )

    def test_retire_one_release_keeps_the_other_serving(self):
        a, b = "ledger_" + "a" * 40, "ledger_" + "b" * 40
        self.migrate(a)
        self.migrate(b)
        for target in (a, a):
            result = command("retire.py", target)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("No schema or runtime role remains", result.stdout)
            self.assertEqual(self.exists(a), (False, False))
        result = command(
            "-c",
            "import django; django.setup(); from django.test import Client; print(Client().get('/healthz').status_code)",
            schema=b,
            DB_USER=b + "_web",
            DB_PASSWORD=self.password,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "200")
        self.assertEqual(command("retire.py", b).returncode, 0)

    def test_retire_refuses_serving_release(self):
        target = "ledger_" + "c" * 40
        self.migrate(target)
        self.assertEqual(command("retire.py", "public").returncode, 2)
        result = command("retire.py", "ledger_shared")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("shared data", result.stderr)
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1 FROM pg_namespace WHERE nspname = %s", ["ledger_shared"])
            self.assertTrue(cursor.fetchone())
        for kwargs in ({"schema": target}, {"KEEP_SCHEMAS": target}):
            result = command("retire.py", target, **kwargs)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(self.exists(target), (True, True))
        with psycopg.connect(
            host=os.getenv("DB_HOST", "db"),
            port=os.getenv("DB_PORT", "5432"),
            dbname=os.getenv("DB_NAME", "ledger"),
            user=target + "_web",
            password=self.password,
        ):
            result = command("retire.py", target)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(self.exists(target), (True, True))
        result = command("retire.py", target)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.exists(target), (False, False))
