from datetime import timedelta

from django.conf import settings
from django.utils import timezone

from shared.history import seed_history
from shared.models import PricePoint

from .catalog import known_model, search_catalog
from .pricing import MODELS, cached_quote
from .provider import BudgetExceeded


def read_models(search=""):
    term = search.strip().casefold()
    if len(term) > 100:
        return {"error": "Search terms must be at most 100 characters."}, 400
    results = search_catalog(term)
    if results is None:
        return {"error": "Catalog unavailable."}, 503
    return results, 200


def read_prices(model=None):
    models = MODELS
    if model is not None:
        name = MODELS.get(model) or (known_model(model) if len(model) <= 255 else None)
        if not name:
            return {"error": "Choose a model from the catalog."}, 404
        models = {model: name}
    offers = []
    over_budget = False
    for model_id, name in models.items():
        try:
            if quote := cached_quote(model_id, name):
                offers.append(quote)
        except BudgetExceeded:
            over_budget = True
    if over_budget and not offers:
        raise BudgetExceeded
    return {
        "offers": offers,
        "unavailable": len(models) - len(offers),
        "source": "live" if settings.ENVIRONMENT in {"production", "preproduction"} else "fixture",
    }, 200 if offers else 503


def read_history(model=None):
    models = MODELS
    if model is not None:
        name = MODELS.get(model) or (known_model(model) if len(model) <= 255 else None)
        if not name:
            return {"error": "Choose a model from the catalog."}, 404
        models = {model: name}
    result = []
    since = timezone.now().date() - timedelta(days=399)
    for model_id, name in models.items():
        seed_history(model_id, timezone.now().date())
        rows = list(
            PricePoint.objects.using("shared")
            .filter(model_id=model_id, day__gte=since, day__lte=timezone.now().date())
            .order_by("day")
        )
        points = [
            {
                "day": row.day.isoformat(),
                "provider": row.provider,
                "input": row.input,
                "cache_read": row.cache_read,
                "output": row.output,
            }
            for row in rows
        ]
        change = None
        if len(points) >= 2:
            first, last = points[0], points[-1]
            change = {
                "since": first["day"],
                **{
                    f"{key}_pct": round((last[key] / first[key] - 1) * 100, 1)
                    if first[key]
                    else None
                    for key in ("input", "output")
                },
            }
        result.append({"id": model_id, "name": name, "points": points, "change": change})
    return {"models": result}, 200
