from django.db import connection
from django.http import JsonResponse


def target_health(get_response):
    def middleware(request):
        # ALB probes use the task's private IP as Host. Keep normal hostname
        # validation for every application route and skip upstream calls here.
        if request.path == "/healthz" and request.method in {"GET", "HEAD"}:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1 FROM ledger_quote LIMIT 1")
            return JsonResponse({"status": "ok"})
        return get_response(request)

    return middleware
