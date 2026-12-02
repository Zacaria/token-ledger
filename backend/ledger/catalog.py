from datetime import timedelta

import httpx
from django.db import transaction
from django.utils import timezone

from .models import CatalogSearch
from .provider import BudgetExceeded, provider_get


def normalize_catalog(payload):
    rows = payload["models"]
    total = payload["count"]
    if not isinstance(rows, list) or type(total) is not int or total < len(rows):
        raise ValueError("Invalid search results")
    models = []
    for row in rows:
        model_id, name = row["id"], row["name"]
        if (
            not isinstance(model_id, str)
            or not 0 < len(model_id) <= 255
            or not isinstance(name, str)
            or not name.strip()
        ):
            raise ValueError("Invalid catalog entry")
        models.append({"id": model_id, "name": name})
    return {"count": total, "models": models}


def search_catalog(term):
    with transaction.atomic():
        row, _ = CatalogSearch.objects.select_for_update().get_or_create(term=term)
        now = timezone.now()
        if row.refresh_after and row.refresh_after > now:
            return row.result
        try:
            result = normalize_catalog(provider_get("models", {"search": term} if term else {}))
        except BudgetExceeded:
            if row.result is None:
                raise
            return {**row.result, "stale": True}
        except (httpx.HTTPError, ValueError, TypeError, KeyError):
            if row.result:
                row.result = {**row.result, "stale": True}
            row.refresh_after = now + timedelta(minutes=15)
        else:
            row.result = {**result, "stale": False}
            row.refresh_after = now + timedelta(days=1)
        row.save()
    return row.result


def known_model(model_id):
    page = CatalogSearch.objects.filter(result__models__contains=[{"id": model_id}]).first()
    if page:
        return next(model["name"] for model in page.result["models"] if model["id"] == model_id)
    return None
