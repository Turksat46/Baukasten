# Vorbelegung je Feld (Field.default) und Schichtmodell (PlatformSettings.shifts). Nur neue Spalten mit
# Standardwert in der Datenbank: Alte Pods, die sie nicht kennen, legen beim Ausrollen weiter Felder an.

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("builder", "0036_seite_db_default"),
    ]

    operations = [
        migrations.AddField(
            model_name="field",
            name="default",
            field=models.CharField(
                blank=True,
                db_default="",
                default="",
                help_text="Steht beim Öffnen eines neuen Formulars schon im Feld, lässt sich aber ändern: ein fester Wert oder heute, schichttag, aktuelle-schicht, aktuelle-stunde, meine-linie, meine-station, ich.",
                max_length=200,
                verbose_name="Vorbelegung (optional)",
            ),
        ),
        migrations.AddField(
            model_name="platformsettings",
            name="shifts",
            field=models.TextField(
                blank=True,
                db_default="",
                default="",
                help_text="Je Zeile Name=Beginn-Ende, z. B. „Früh=06:00-14:00“. Lücken sind erlaubt, Überlappungen nicht. Eine Nachtschicht gehört zu dem Tag, an dem sie beginnt.",
                verbose_name="Schichtmodell",
            ),
        ),
    ]
