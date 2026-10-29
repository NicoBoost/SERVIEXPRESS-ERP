# Iteration 3 permissions and internal-document snapshot fields.

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('billing', '0002_initial'),
    ]

    operations = [
        migrations.AlterModelOptions(
            name='boleta',
            options={'permissions': [('issue_boleta', 'Puede emitir boletas internas')]},
        ),
        migrations.AddField(
            model_name='boleta',
            name='datos_documento',
            field=models.TextField(default='{}'),
        ),
        migrations.AddField(
            model_name='boleta',
            name='tipo_documento',
            field=models.CharField(default='INTERNO', editable=False, max_length=24),
        ),
    ]
