from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('pages', '0037_newsimage_alt_translations_and_more'),
    ]

    operations = [
        migrations.DeleteModel(
            name='DailyStats',
        ),
        migrations.DeleteModel(
            name='Visitor',
        ),
    ]
