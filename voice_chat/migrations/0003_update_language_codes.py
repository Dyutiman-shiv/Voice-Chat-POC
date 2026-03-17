# myapp/migrations/0003_shorten_language_code_field.py
from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [
        ('voice_chat', '0001_initial'),
    ]
    operations = [
        migrations.AlterField(
            model_name='ttsconfiguration',
            name='language_code',
            field=models.CharField(max_length=2, default='en'),
        ),
    ]
