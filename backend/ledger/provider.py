from datetime import timedelta

import httpx
from django.conf import settings
from django.db import transaction
from django.utils import timezone

from .models import RequestBudget


class BudgetExceeded(Exception):
    pass


def provider_get(endpoint, params):
    with transaction.atomic():
        budget, _ = RequestBudget.objects.select_for_update().get_or_create(pk=1)
        now = timezone.now()
        recent = [t for t in budget.recent if t > now.timestamp() - 60]
        if (budget.blocked_until and now < budget.blocked_until) or len(recent) >= 16:
            raise BudgetExceeded
        budget.recent = [*recent, now.timestamp()]
        budget.save(update_fields=["recent"])
    response = httpx.get(f"{settings.PROVIDER_BASE}/{endpoint}", params=params, timeout=3)
    if response.status_code == 429:
        delay = response.headers.get("Retry-After", "")
        seconds = (
            min(int(delay), 86400) if delay.isascii() and delay.isdigit() and len(delay) < 8 else 60
        )
        RequestBudget.objects.filter(pk=1).update(
            blocked_until=timezone.now() + timedelta(seconds=seconds)
        )
    response.raise_for_status()
    return response.json()
