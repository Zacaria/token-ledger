"""Retire an unused release schema and its runtime login."""

import os
import re
import sys

import django
from django.conf import settings
from django.db import connection
from psycopg import sql

if len(sys.argv) != 2 or not re.fullmatch(r"ledger_[a-z0-9_]{1,48}", sys.argv[1]):
    print("Usage: python retire.py ledger_<schema>", file=sys.stderr)
    sys.exit(2)
target = sys.argv[1]
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "ledger.settings")
django.setup()


def refuse(reason):
    print(f"Cannot retire {target}: {reason}", file=sys.stderr)
    sys.exit(1)


if target == settings.SHARED_SCHEMA:
    refuse("it holds shared data that outlives every release")
if target == settings.SCHEMA:
    refuse("this process is configured to serve it")
if target in {name.strip() for name in os.getenv("KEEP_SCHEMAS", "").split(",")}:
    refuse("it is in KEEP_SCHEMAS")

with connection.cursor() as cursor:
    cursor.execute("SELECT pg_advisory_lock(hashtextextended(%s, 0))", [target])
    try:
        cursor.execute("SELECT 1 FROM pg_stat_activity WHERE usename = %s", [target + "_web"])
        if cursor.fetchone():
            refuse("runtime sessions are still connected")
        cursor.execute(sql.SQL("DROP SCHEMA IF EXISTS {} CASCADE").format(sql.Identifier(target)))
        cursor.execute(sql.SQL("DROP ROLE IF EXISTS {}").format(sql.Identifier(target + "_web")))
        cursor.execute("SELECT 1 FROM pg_namespace WHERE nspname = %s", [target])
        schema_left = cursor.fetchone()
        cursor.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", [target + "_web"])
        if schema_left or cursor.fetchone():
            refuse("schema or role remains")
        cursor.execute(
            "SELECT nspname FROM pg_namespace WHERE nspname LIKE %s ORDER BY nspname",
            [r"ledger\_%"],
        )
        print(f"Retired {target}")
        print("No schema or runtime role remains for this release")
        print("Remaining ledger schemas: " + ", ".join(row[0] for row in cursor.fetchall()))
    finally:
        cursor.execute("SELECT pg_advisory_unlock(hashtextextended(%s, 0))", [target])
