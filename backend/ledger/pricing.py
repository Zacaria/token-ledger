import math
from datetime import datetime, timedelta

import httpx
from django.db import transaction
from django.utils import timezone

from .models import Quote
from .provider import BudgetExceeded, provider_get

MODELS = {
    "deepseek/deepseek-v3.2": "DeepSeek V3.2",
    "openai/gpt-oss-120b": "GPT-OSS 120B",
    "meta-llama/llama-3.3-70b-instruct": "Llama 3.3 70B",
}
TTL = timedelta(hours=6)
COOLDOWN = timedelta(minutes=15)


def normalize(payload, model_id):
    offer = payload["cheapest"]
    if (
        payload["model"]["id"] != model_id
        or offer["currency"] != "USD"
        or not isinstance(offer["provider"], str)
        or not offer["provider"]
        or not isinstance(offer["stale"], bool)
    ):
        raise ValueError("Unexpected offer")
    cache_read = offer.get("cache_read_per_1M")
    rates = [offer["input_per_1M"], offer["output_per_1M"]]
    if cache_read is not None:
        rates.append(cache_read)
    for value in rates:
        if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
            raise ValueError("Invalid unit price")
    if datetime.fromisoformat(offer["checked_at"]).tzinfo is None:
        raise ValueError("Expected timestamp with offset")
    return {
        "provider": offer["provider"],
        "input": offer["input_per_1M"],
        "cache_read": cache_read,
        "output": offer["output_per_1M"],
        "checked_at": offer["checked_at"],
        "stale": offer["stale"],
    }


def cached_quote(model_id, name=None):
    with transaction.atomic():
        row, _ = Quote.objects.select_for_update().get_or_create(model_id=model_id)
        now = timezone.now()
        expired = (
            not row.fetched_at
            or now - row.fetched_at >= TTL
            or "cache_read" not in (row.offer or {})
        )
        if expired and (not row.retry_after or row.retry_after <= now):
            try:
                payload = provider_get("cheapest", {"model": model_id, "limit": 1})
                row.offer = normalize(payload, model_id)
            except BudgetExceeded:
                if row.offer is None:
                    raise
            except (httpx.HTTPError, KeyError, TypeError, ValueError):
                row.retry_after = now + COOLDOWN
            else:
                row.fetched_at = now
                row.retry_after = None
                expired = False
            row.save()
    if row.offer is None:
        return None
    result = {
        **row.offer,
        "cache_read": row.offer.get("cache_read"),
        "id": model_id,
        "name": MODELS.get(model_id, name or model_id),
        "stale": bool(expired or row.offer["stale"]),
    }
    if not result["stale"]:
        from shared.history import record_daily

        record_daily(model_id, result)
    return result
