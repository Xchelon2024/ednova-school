import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('results', '0007_alter_result_student_subject'),
        ('students', '0002_alter_student_id_alter_studentsubject_id'),
    ]

    operations = [
        migrations.AlterField(
            model_name='result',
            name='student_subject',
            field=models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to='students.studentsubject'),
        ),
    ]
