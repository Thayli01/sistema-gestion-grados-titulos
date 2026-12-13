"""Versión compartida de la caché de catálogos (T030; research R11).

La secuencia da valores que nunca se repiten, aunque la transacción que los pidió se revierta:
una clave de Redis escrita con datos que luego se revirtieron no vuelve a leerse nunca.
"""

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("catalogos", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="VersionCacheCatalogo",
            fields=[
                (
                    "catalogo",
                    models.CharField(max_length=40, primary_key=True, serialize=False),
                ),
                ("version", models.BigIntegerField()),
            ],
            options={
                "db_table": "catalogos_version_cache",
            },
        ),
        migrations.RunSQL(
            sql="CREATE SEQUENCE catalogos_version_cache_seq AS bigint",
            reverse_sql="DROP SEQUENCE catalogos_version_cache_seq",
        ),
    ]
