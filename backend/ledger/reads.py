from django.conf import settings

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
