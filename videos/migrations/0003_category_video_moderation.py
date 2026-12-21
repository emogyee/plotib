from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


def migrate_categories_and_approve_existing_videos(apps, schema_editor):
    Category = apps.get_model('videos', 'Category')
    Video = apps.get_model('videos', 'Video')
    database = schema_editor.connection.alias

    category_field = Video._meta.get_field('category')
    category_names = {
        value for value, label in category_field.choices or ()
    }
    category_names.update(
        Video.objects.using(database)
        .values_list('category', flat=True)
        .distinct()
    )

    categories = {}
    for raw_name in sorted(category_names, key=lambda value: value or ''):
        name = raw_name or 'Uncategorized'
        category, _ = Category.objects.using(database).get_or_create(
            name=name,
            defaults={'is_active': True},
        )
        categories[raw_name] = category
        Video.objects.using(database).filter(category=raw_name).update(
            category_new_id=category.pk,
        )

    uncategorized = categories.get('')
    if uncategorized is None:
        uncategorized, _ = Category.objects.using(database).get_or_create(
            name='Uncategorized',
            defaults={'is_active': True},
        )
    Video.objects.using(database).filter(category_new__isnull=True).update(
        category_new_id=uncategorized.pk,
    )
    Video.objects.using(database).update(status='approved')


def restore_category_names(apps, schema_editor):
    Video = apps.get_model('videos', 'Video')
    database = schema_editor.connection.alias
    batch = []

    for video in (
        Video.objects.using(database)
        .select_related('category_new')
        .iterator()
    ):
        video.category = video.category_new.name
        batch.append(video)
        if len(batch) == 500:
            Video.objects.using(database).bulk_update(batch, ['category'])
            batch.clear()

    if batch:
        Video.objects.using(database).bulk_update(batch, ['category'])


class Migration(migrations.Migration):

    dependencies = [
        ('videos', '0002_alter_video_options_alter_video_thumbnail_and_more'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='Category',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(max_length=50, unique=True)),
                ('is_active', models.BooleanField(default=True)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
            ],
            options={
                'ordering': ['name'],
            },
        ),
        migrations.AddField(
            model_name='video',
            name='category_new',
            field=models.ForeignKey(
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name='videos',
                to='videos.category',
            ),
        ),
        migrations.AddField(
            model_name='video',
            name='status',
            field=models.CharField(
                choices=[
                    ('pending', 'Pending'),
                    ('approved', 'Approved'),
                    ('rejected', 'Rejected'),
                ],
                db_index=True,
                default='pending',
                max_length=10,
            ),
        ),
        migrations.AddField(
            model_name='video',
            name='moderation_reason',
            field=models.TextField(blank=True),
        ),
        migrations.AddField(
            model_name='video',
            name='moderated_at',
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='video',
            name='moderated_by',
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name='moderated_videos',
                to=settings.AUTH_USER_MODEL,
            ),
        ),
        migrations.RunPython(
            migrate_categories_and_approve_existing_videos,
            restore_category_names,
        ),
        migrations.AlterField(
            model_name='video',
            name='category_new',
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name='videos',
                to='videos.category',
            ),
        ),
        migrations.RemoveIndex(
            model_name='video',
            name='video_category_views_idx',
        ),
        migrations.RemoveField(
            model_name='video',
            name='category',
        ),
        migrations.RenameField(
            model_name='video',
            old_name='category_new',
            new_name='category',
        ),
        migrations.AddIndex(
            model_name='video',
            index=models.Index(
                fields=['category', '-views'],
                name='video_category_views_idx',
            ),
        ),
        migrations.AddIndex(
            model_name='video',
            index=models.Index(
                fields=['status', '-uploaded_at'],
                name='video_status_upload_idx',
            ),
        ),
    ]
