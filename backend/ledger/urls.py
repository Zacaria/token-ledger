from django.conf import settings
from django.http import FileResponse, JsonResponse
from django.urls import path, re_path
from django.views.decorators.http import require_safe

from .comparisons import create_comparison, get_comparison
from .mcp import mcp
from .provider import BudgetExceeded
from .reads import read_history, read_models, read_prices


@require_safe
def index(request):
    return FileResponse((settings.WEB_ROOT / "index.html").open("rb"), content_type="text/html")


def public_read(reader, argument):
    try:
        body, status = reader(argument)
        return JsonResponse(body, status=status)
    except BudgetExceeded:
        return JsonResponse(
            {"error": "Provider request budget reached. Try again shortly."},
            status=429,
            headers={"Retry-After": "60"},
        )


@require_safe
def prices(request):
    return public_read(read_prices, request.GET.get("model"))


@require_safe
def history(request):
    return public_read(read_history, request.GET.get("model"))


@require_safe
def catalog(request):
    return public_read(read_models, request.GET.get("search", ""))


@require_safe
def api_index(request):
    return JsonResponse(
        {
            "name": "Token Ledger",
            "version": "1",
            "models": "/api/v1/models",
            "prices": "/api/v1/prices",
            "history": "/api/v1/prices/history",
            "mcp": "/mcp",
            "docs": "/docs/",
            "openapi": "/docs/openapi.yaml",
            "rates": "USD per million tokens",
            "examples": {
                "search": "/api/v1/models?search=deepseek",
                "model_quote": "/api/v1/prices?model=deepseek/deepseek-v3.2",
                "starter_quotes": "/api/v1/prices",
                "history": "/api/v1/prices/history?model=deepseek/deepseek-v3.2",
            },
            "fields": {
                "input": "Regular input price",
                "cache_read": "Cached input price, null when unavailable",
                "output": "Output price",
                "stale": "Last available quote or upstream marked stale",
            },
            "mcp_transport": "Streamable HTTP, tools: search_models, get_prices, get_price_history",
            "limits": {
                "per_connection_address_per_minute": settings.PUBLIC_PEER_PER_MINUTE,
                "per_release_per_minute": settings.PUBLIC_TOTAL_PER_MINUTE,
                "per_release_per_utc_day": settings.PUBLIC_TOTAL_PER_DAY,
                "on_limit": "HTTP 429 with Retry-After in seconds",
            },
        }
    )


urlpatterns = [
    path("", index),
    re_path(r"^c/[A-Za-z0-9_-]{1,64}/?$", index),
    path("api/comparisons", create_comparison),
    re_path(r"^api/comparisons/(?P<link_id>[A-Za-z0-9_-]{1,64})$", get_comparison),
    path("api/models", catalog),
    path("api/prices", prices),
    path("api/prices/history", history),
    path("api/v1", api_index),
    path("api/v1/models", catalog),
    path("api/v1/prices", prices),
    path("api/v1/prices/history", history),
    path("mcp", mcp),
]
