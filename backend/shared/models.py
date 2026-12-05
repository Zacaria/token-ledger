from django.db import models


class SharedComparison(models.Model):
    id = models.CharField(max_length=32, primary_key=True)
    payload = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(db_index=True)


class PricePoint(models.Model):
    model_id = models.CharField(max_length=255)
    day = models.DateField()
    provider = models.CharField(max_length=255)
    input = models.FloatField()
    cache_read = models.FloatField(null=True)
    output = models.FloatField()
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["model_id", "day"], name="price_point_model_day")
        ]
