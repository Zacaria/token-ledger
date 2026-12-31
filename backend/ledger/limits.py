import time

from django.conf import settings
from django.db import transaction
from django.http import JsonResponse
from django.utils.crypto import salted_hmac

from .models import PublicBudget
from .usage import count


def retry_after(peer):
    peer_key = salted_hmac("public-budget", peer).hexdigest()
    with transaction.atomic():
        row, _ = PublicBudget.objects.select_for_update().get_or_create(pk=1)
        now = int(time.time())
        minute, day = now // 60, now // 86400
        if row.day != day:
            row.day, row.day_count = day, 0
        if row.minute != minute:
            row.minute, row.minute_count, row.peers = minute, 0, {}
        if row.day_count >= settings.PUBLIC_TOTAL_PER_DAY:
            return 86400 - now % 86400
        peer_count = row.peers.get(peer_key, 0)
        if (
            row.minute_count >= settings.PUBLIC_TOTAL_PER_MINUTE
            or peer_count >= settings.PUBLIC_PEER_PER_MINUTE
        ):
            return 60 - now % 60
        row.peers[peer_key] = peer_count + 1
        row.minute_count += 1
        row.day_count += 1
        row.save()
    return 0


def public_limits(get_response):
    def middleware(request):
        if not (request.path.startswith("/api/") or request.path.rstrip("/") == "/mcp"):
            return get_response(request)
        # Use the immediate connection identity. Clients cannot assign themselves
        # a new quota by sending a different forwarding header.
        delay = retry_after(request.META.get("REMOTE_ADDR") or "unknown")
        if delay:
            response = JsonResponse(
                {"error": "Public request limit reached."},
                status=429,
                headers={"Retry-After": str(delay), "Cache-Control": "no-store"},
            )
        else:
            response = get_response(request)
        # /api/v1 alone is the discovery page, and /api/ serves the web app itself.
        if request.path.startswith("/api/v1/") and request.method == "GET":
            if response.status_code == 200:
                count(request, "api")
        if request.path.startswith("/api/v1"):
            response["Access-Control-Allow-Origin"] = "*"
            response["Access-Control-Expose-Headers"] = "Retry-After"
        return response

    return middleware
