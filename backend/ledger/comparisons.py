import json
import re

from django.http import JsonResponse
from django.views.decorators.http import require_GET, require_POST

from shared.links import create_link, read_link

WORKLOAD_KEYS = {"input", "output", "requests", "cachedPercent"}


def validate(payload):
    if not isinstance(payload, dict):
        raise ValueError("Invalid payload.")
    models = payload.get("models")
    if not isinstance(models, list) or not 1 <= len(models) <= 20:
        raise ValueError("Invalid models.")
    if any(not isinstance(m, str) or not 1 <= len(m) <= 255 for m in models):
        raise ValueError("Invalid models.")
    if len(set(models)) != len(models):
        raise ValueError("Models must be unique.")
    work = payload.get("workload")
    if not isinstance(work, dict) or set(work) != WORKLOAD_KEYS:
        raise ValueError("Invalid workload.")
    if any(
        not isinstance(v, str) or len(v) > 16 or not re.fullmatch(r"[0-9.]*", v)
        for v in work.values()
    ):
        raise ValueError("Invalid workload.")
    selected = payload.get("selected")
    if selected is not None and (not isinstance(selected, str) or selected not in models):
        raise ValueError("Invalid selected model.")
    return {"models": models, "workload": work, "selected": selected}


@require_POST
def create_comparison(request):
    if request.content_type != "application/json":
        return JsonResponse({"error": "Expected application/json."}, status=415)
    body = request.read(4097)
    if len(body) > 4096:
        return JsonResponse({"error": "Request body too large."}, status=413)
    try:
        payload = validate(json.loads(body))
    except (ValueError, UnicodeDecodeError, RecursionError):
        return JsonResponse({"error": "Invalid comparison."}, status=400)
    link = create_link(payload)
    return JsonResponse(
        {"id": link.id, "url": f"/c/{link.id}", "expires_at": link.expires_at.isoformat()},
        status=201,
    )


@require_GET
def get_comparison(request, link_id):
    result = read_link(link_id)
    if result == "expired":
        return JsonResponse({"error": "This link has expired."}, status=410)
    if result is None:
        return JsonResponse({"error": "Link not found."}, status=404)
    return JsonResponse(result)
