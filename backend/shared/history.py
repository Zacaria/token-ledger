import logging
import math
from datetime import date
from threading import Lock

import httpx
from django.db import DatabaseError
from django.utils import timezone

from ledger.provider import BudgetExceeded, provider_get

from .models import PricePoint

logger = logging.getLogger(__name__)
_seen = set()
_lock = Lock()


def seed_points(model_id, provider, payload):
    rows = payload["history"]
    if not isinstance(rows, list):
        raise ValueError("Invalid history")
    best = {}
    for row in rows:
        if row["provider"] != provider or row["variant"] != "":
            continue
        day = date.fromisoformat(row["period"])
        rates = row["input_last"], row["output_last"]
        if any(type(x) not in (int, float) or not math.isfinite(x) or x < 0 for x in rates):
            raise ValueError("Invalid historical rate")
        if day not in best or sum(rates) < sum(best[day]):
            best[day] = rates
    return [
        PricePoint(
            model_id=model_id,
            day=day,
            provider=provider,
            input=rates[0],
            output=rates[1],
            cache_read=None,
        )
        for day, rates in best.items()
    ]


def record_daily(model_id, offer):
    today = timezone.now().date()
    key = model_id, today
    with _lock:
        if key in _seen:
            return
        try:
            PricePoint.objects.using("shared").bulk_create(
                [
                    PricePoint(
                        model_id=model_id,
                        day=today,
                        provider=offer["provider"],
                        input=offer["input"],
                        cache_read=offer.get("cache_read"),
                        output=offer["output"],
                    )
                ],
                ignore_conflicts=True,
            )
            _seen.add(key)
        except DatabaseError:
            logger.exception("Unable to record shared price history")


_seeded = set()


def seed_history(model_id, today):
    points = PricePoint.objects.using("shared")
    if model_id in _seeded or points.filter(model_id=model_id, day__lt=today).exists():
        return
    latest = points.filter(model_id=model_id, day=today).first()
    if latest is None:
        return
    # Claim the attempt atomically without holding the lock across the network call.
    with _lock:
        if model_id in _seeded:
            return
        _seeded.add(model_id)
    try:
        payload = provider_get(
            "history",
            {"model": model_id, "days": 90, "granularity": "day", "provider": latest.provider},
        )
        seeds = seed_points(model_id, latest.provider, payload)
        points.bulk_create([p for p in seeds if p.day < today], ignore_conflicts=True)
    except (
        BudgetExceeded,
        httpx.HTTPError,
        KeyError,
        TypeError,
        ValueError,
        OverflowError,
        DatabaseError,
    ):
        pass
