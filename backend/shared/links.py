import secrets
from datetime import timedelta

from django.utils import timezone

from .models import SharedComparison

LINK_TTL = timedelta(days=30)


def create_link(payload):
    now = timezone.now()
    links = SharedComparison.objects.using("shared")
    links.filter(expires_at__lte=now).delete()
    return links.create(id=secrets.token_urlsafe(16), payload=payload, expires_at=now + LINK_TTL)


def read_link(link_id):
    links = SharedComparison.objects.using("shared")
    link = links.filter(pk=link_id).first()
    if link is None:
        return None
    if link.expires_at <= timezone.now():
        links.filter(pk=link_id).delete()
        return "expired"
    return {**link.payload, "expires_at": link.expires_at.isoformat()}
