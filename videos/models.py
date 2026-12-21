
from django.db import models
from django.contrib.auth.models import User


class Video(models.Model):
    CATEGORY_CHOICES = [
        ('Technology', 'Technology'),
        ('Education', 'Education'),
        ('Entertainment', 'Entertainment'),
        ('Gaming', 'Gaming'),
        ('Lectures', 'Lectures'),
        ('Sports', 'Sports'),
        ('Other', 'Other'),
    ]

    uploaded_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='videos')
    title = models.CharField(max_length=200)
    description = models.TextField()
    video_file = models.FileField(upload_to='videos/')
    thumbnail = models.ImageField(upload_to='thumbnails/', blank=True, null=True)
    category = models.CharField(max_length=50, choices=CATEGORY_CHOICES, default='Other')
    views = models.PositiveIntegerField(default=0)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-uploaded_at']
        indexes = [
            models.Index(fields=['-uploaded_at'], name='video_upload_date_idx'),
            models.Index(fields=['category', '-views'], name='video_category_views_idx'),
        ]

    def __str__(self):
        return self.title
