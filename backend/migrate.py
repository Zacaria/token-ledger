"""Prepare the image's isolated schema before starting its web service."""

import os

import django
from django.conf import settings
from django.core.management import call_command
from django.db import connection
from psycopg import sql

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "ledger.settings")
django.setup()
with connection.cursor() as cursor:
    cursor.execute("SELECT pg_advisory_lock(hashtextextended(%s, 0))", [settings.SCHEMA])
    try:
        cursor.execute(
            sql.SQL("CREATE SCHEMA IF NOT EXISTS {}").format(sql.Identifier(settings.SCHEMA))
        )
        call_command("migrate", "ledger", interactive=False)
        if "RUNTIME_PASSWORD" in os.environ:
            schema = sql.Identifier(settings.SCHEMA)
            username = settings.SCHEMA + "_web"
            role = sql.Identifier(username)
            cursor.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", [username])
            verb = sql.SQL("ALTER ROLE") if cursor.fetchone() else sql.SQL("CREATE ROLE")
            cursor.execute(
                sql.SQL("{} {} LOGIN PASSWORD {}").format(
                    verb, role, sql.Literal(os.environ["RUNTIME_PASSWORD"])
                )
            )
            cursor.execute(sql.SQL("GRANT USAGE ON SCHEMA {} TO {}").format(schema, role))
            cursor.execute(
                sql.SQL(
                    "GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA {} TO {}"
                ).format(schema, role)
            )
            cursor.execute(
                sql.SQL("GRANT USAGE ON ALL SEQUENCES IN SCHEMA {} TO {}").format(schema, role)
            )
    finally:
        cursor.execute("SELECT pg_advisory_unlock(hashtextextended(%s, 0))", [settings.SCHEMA])

    # The shared schema belongs to no release: never drop it or migrate shared to zero.
    cursor.execute("SELECT pg_advisory_lock(hashtextextended(%s, 0))", [settings.SHARED_SCHEMA])
    try:
        schema = sql.Identifier(settings.SHARED_SCHEMA)
        group_name = settings.SHARED_SCHEMA + "_rw"
        group = sql.Identifier(group_name)
        cursor.execute(sql.SQL("CREATE SCHEMA IF NOT EXISTS {}").format(schema))
        call_command("migrate", "shared", database="shared", interactive=False)
        cursor.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", [group_name])
        if not cursor.fetchone():
            cursor.execute(sql.SQL("CREATE ROLE {} NOLOGIN").format(group))
        cursor.execute(sql.SQL("GRANT USAGE ON SCHEMA {} TO {}").format(schema, group))
        cursor.execute(
            sql.SQL("GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA {} TO {}").format(
                schema, group
            )
        )
        cursor.execute(
            sql.SQL("GRANT USAGE ON ALL SEQUENCES IN SCHEMA {} TO {}").format(schema, group)
        )
        if "RUNTIME_PASSWORD" in os.environ:
            cursor.execute(
                sql.SQL("GRANT {} TO {}").format(group, sql.Identifier(settings.SCHEMA + "_web"))
            )
    finally:
        cursor.execute(
            "SELECT pg_advisory_unlock(hashtextextended(%s, 0))", [settings.SHARED_SCHEMA]
        )
