from django.db import models


class Quote(models.Model):
    model_id = models.CharField(max_length=255, primary_key=True)
    offer = models.JSONField(null=True)
    fetched_at = models.DateTimeField(null=True)
    retry_after = models.DateTimeField(null=True)


class CatalogSearch(models.Model):
    term = models.CharField(max_length=100, primary_key=True)
    result = models.JSONField(null=True)
    refresh_after = models.DateTimeField(null=True)


class RequestBudget(models.Model):
    # A single row coordinates outbound requests across Gunicorn workers.
    recent = models.JSONField(default=list)
    blocked_until = models.DateTimeField(null=True)


class PublicBudget(models.Model):
    # One bounded row per release. Peer counters expire together each minute.
    minute = models.BigIntegerField(default=0)
    day = models.BigIntegerField(default=0)
    minute_count = models.PositiveIntegerField(default=0)
    day_count = models.PositiveIntegerField(default=0)
    peers = models.JSONField(default=dict)
