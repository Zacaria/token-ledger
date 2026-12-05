from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("shared", "0001_initial")]

    operations = [
        migrations.CreateModel(
            name="SharedComparison",
            fields=[
                ("id", models.CharField(max_length=32, primary_key=True, serialize=False)),
                ("payload", models.JSONField()),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("expires_at", models.DateTimeField(db_index=True)),
            ],
        ),
    ]
