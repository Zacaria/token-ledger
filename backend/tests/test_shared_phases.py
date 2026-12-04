"""Exercise the shared expand/backfill/contract protocol with real Django releases."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "ledger.settings")
django.setup()
from django.db import connection  # noqa: E402


class SharedPhaseTests(unittest.TestCase):
    def test_real_releases_share_a_forward_only_history(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "fork_settings.py").write_text(
                "from ledger.settings import *\nimport os\n"
                "INSTALLED_APPS=['ledger',os.environ['FORK_APP']]\n"
            )
            models = [
                "from django.db import models\nclass Sample(models.Model):\n"
                " key=models.CharField(max_length=100,unique=True)\n"
                " price=models.FloatField()\n",
                "from django.db import models\nclass Sample(models.Model):\n"
                " key=models.CharField(max_length=100,unique=True)\n"
                " price=models.FloatField(null=True)\n price_usd=models.FloatField(null=True)\n",
                "from django.db import models\nclass Sample(models.Model):\n"
                " key=models.CharField(max_length=100,unique=True)\n"
                " price_usd=models.FloatField(null=True)\n",
            ]
            migrations = [
                "from django.db import migrations,models\nclass Migration(migrations.Migration):\n"
                " initial=True\n dependencies=[]\n operations=[migrations.CreateModel(name='Sample',fields=[('id',models.BigAutoField(primary_key=True)),('key',models.CharField(max_length=100,unique=True)),('price',models.FloatField())])]\n",
                "from django.db import migrations,models\nclass Migration(migrations.Migration):\n"
                " dependencies=[('shared','0001_initial')]\n operations=[migrations.AddField('sample','price_usd',models.FloatField(null=True))]\n",
                "from django.db import migrations,models\n"
                "def copy(apps,schema_editor):\n"
                " Sample=apps.get_model('shared','Sample')\n"
                " Sample.objects.using(schema_editor.connection.alias).filter(price_usd__isnull=True).update(price_usd=models.F('price'))\n"
                "class Migration(migrations.Migration):\n dependencies=[('shared','0002_expand')]\n"
                " operations=[migrations.RunPython(copy,migrations.RunPython.noop),migrations.AlterField('sample','price',models.FloatField(null=True))]\n",
                "from django.db import migrations\nCONTRACT='Old releases have been retired'\n"
                "class Migration(migrations.Migration):\n dependencies=[('shared','0003_copy')]\n"
                " operations=[migrations.RemoveField('sample','price')]\n",
            ]
            names = ["0001_initial", "0002_expand", "0003_copy", "0004_remove"]
            for i in range(1, 5):
                app = root / f"v{i}"
                (app / "migrations").mkdir(parents=True)
                (app / "__init__.py").touch()
                (app / "migrations" / "__init__.py").touch()
                (app / "apps.py").write_text(
                    f"from django.apps import AppConfig\nclass Config(AppConfig):\n name='v{i}'\n label='shared'\n"
                )
                (app / "models.py").write_text(models[0 if i == 1 else 1 if i == 2 else 2])
                for name, content in zip(names[:i], migrations[:i]):
                    (app / "migrations" / f"{name}.py").write_text(content)

            def env(version, release):
                return {
                    **os.environ,
                    "PYTHONPATH": folder + os.pathsep + os.environ.get("PYTHONPATH", ""),
                    "DJANGO_SETTINGS_MODULE": "fork_settings",
                    "FORK_APP": f"v{version}",
                    "SHARED_SCHEMA": "ledger_shared_phases",
                    "RELEASE_SCHEMA": release,
                }

            def run(version, release, code=None, extra=None):
                args = (
                    [sys.executable, "migrate.py"] if code is None else [sys.executable, "-c", code]
                )
                return subprocess.run(
                    args,
                    env={**env(version, release), **(extra or {})},
                    text=True,
                    capture_output=True,
                    check=True,
                )

            with connection.cursor() as cursor:
                cursor.execute("DROP SCHEMA IF EXISTS ledger_shared_phases CASCADE")
            run(1, "ledger_phase_old")
            run(2, "ledger_phase_new")
            worker = """import django,sys,time
django.setup()
from django.apps import apps
S=apps.get_model('shared','Sample')
version=int(sys.argv[1]); mine=sys.argv[2]; other=sys.argv[3]
for i in range(50):
 defaults={'price':float(i)}
 if version==2: defaults['price_usd']=float(i)
 S.objects.update_or_create(key=mine,defaults=defaults)
for i in range(200):
 if S.objects.filter(key=other).exists(): break
 time.sleep(.05)
else: raise AssertionError('other release row missing')
assert S.objects.get(key=other).key==other
"""
            procs = [
                subprocess.Popen(
                    [sys.executable, "-c", worker, str(v), own, other],
                    env=env(v, rel),
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                )
                for v, rel, own, other in [
                    (1, "ledger_phase_old", "old", "new"),
                    (2, "ledger_phase_new", "new", "old"),
                ]
            ]
            for proc in procs:
                out, err = proc.communicate(timeout=90)
                self.assertEqual(proc.returncode, 0, out + err)
            run(3, "ledger_phase_next")
            run(
                2,
                "ledger_phase_new",
                "import django; django.setup(); from django.apps import apps; S=apps.get_model('shared','Sample'); assert not S.objects.filter(price_usd__isnull=True).exists(); S.objects.update_or_create(key='v2',defaults={'price':1,'price_usd':1})",
            )
            run(4, "ledger_phase_contract", extra={"RUNTIME_PASSWORD": "phase-test-only"})
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT column_name FROM information_schema.columns WHERE table_schema='ledger_shared_phases' AND table_name='shared_sample'"
                )
                self.assertNotIn("price", [r[0] for r in cursor.fetchall()])
                cursor.execute(
                    "SELECT name FROM ledger_shared_phases.django_migrations WHERE app='shared' ORDER BY name"
                )
                self.assertEqual([r[0] for r in cursor.fetchall()], names)
                for schema in [
                    "ledger_phase_old",
                    "ledger_phase_new",
                    "ledger_phase_next",
                    "ledger_phase_contract",
                ]:
                    cursor.execute(
                        f"SELECT count(*) FROM {schema}.django_migrations WHERE app=%s", ["shared"]
                    )
                    self.assertEqual(cursor.fetchone()[0], 0)
                cursor.execute(
                    "SELECT has_schema_privilege('ledger_phase_contract_web','ledger_shared_phases','CREATE'), has_table_privilege('ledger_phase_contract_web','ledger_shared_phases.shared_sample','SELECT,INSERT,UPDATE,DELETE')"
                )
                self.assertEqual(cursor.fetchone(), (False, True))
                cursor.execute("SET ROLE ledger_phase_contract_web")
                try:
                    cursor.execute(
                        "INSERT INTO ledger_shared_phases.shared_sample (key, price_usd) VALUES ('runtime', 1)"
                    )
                    cursor.execute(
                        "UPDATE ledger_shared_phases.shared_sample SET price_usd=2 WHERE key='runtime'"
                    )
                    cursor.execute(
                        "SELECT price_usd FROM ledger_shared_phases.shared_sample WHERE key='runtime'"
                    )
                    self.assertEqual(cursor.fetchone()[0], 2)
                    cursor.execute(
                        "DELETE FROM ledger_shared_phases.shared_sample WHERE key='runtime'"
                    )
                finally:
                    cursor.execute("RESET ROLE")
                # Drop the disposable release schema first, as retirement does, then its role.
                cursor.execute("DROP SCHEMA ledger_phase_contract CASCADE")
                cursor.execute("DROP ROLE ledger_phase_contract_web")
            run(
                3,
                "ledger_phase_next",
                "import django; django.setup(); from django.apps import apps; S=apps.get_model('shared','Sample'); assert S.objects.get(key='old').price_usd==49; S.objects.update_or_create(key='v3',defaults={'price_usd':2})",
            )
            run(
                4,
                "ledger_phase_new",
                "import django; django.setup(); from django.apps import apps; S=apps.get_model('shared','Sample'); assert S.objects.get(key='v3').price_usd==2; S.objects.update_or_create(key='v4',defaults={'price_usd':3})",
            )
            obsolete = subprocess.run(
                [
                    sys.executable,
                    "-c",
                    "import django; django.setup(); from django.apps import apps; list(apps.get_model('shared','Sample').objects.all())",
                ],
                env=env(1, "ledger_phase_old"),
                capture_output=True,
            )
            self.assertNotEqual(obsolete.returncode, 0)
