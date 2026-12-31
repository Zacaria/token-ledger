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


def catalog_models(model):
    if model is None:
        return MODELS
    if not model or len(model) > 255:
        return None
    name = MODELS.get(model) or known_model(model)
    if name:
        return {model: name}
    result = search_catalog(model.casefold()[:100])
    if result is None:
        return {}
    name = next((entry["name"] for entry in result["models"] if entry["id"] == model), None)
    if name:
        return {model: name}
    if result.get("stale") or result["count"] > len(result["models"]):
        return {}
    return None


NOT_IN_CATALOG = {"error": "Choose a model from the catalog."}, 404


def read_prices(model=None):
    models = catalog_models(model)
    if models is None:
        return NOT_IN_CATALOG
    if not models:
        return {"error": "Catalog unavailable."}, 503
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
    models = catalog_models(model)
    if models is None:
        return NOT_IN_CATALOG
    if not models:
        return {"error": "Catalog unavailable."}, 503
    result = []
    today = timezone.now().date()
    for model_id, name in models.items():
        history = PricePoint.objects.using("shared").filter(model_id=model_id)
        if not history.filter(day=today).exists():
            # Seeding older prices needs the provider from today's quote.
            try:
                cached_quote(model_id, name)
            except BudgetExceeded:
                pass
        seed_history(model_id, today)
        rows = list(
            history.filter(day__gte=today - timedelta(days=399), day__lte=today).order_by("day")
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
