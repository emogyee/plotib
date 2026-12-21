
from django.db import models
from django.contrib.auth.models import User


class Category(models.Model):
    name = models.CharField(max_length=50, unique=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name


class Video(models.Model):
    STATUS_PENDING = 'pending'
    STATUS_APPROVED = 'approved'
    STATUS_REJECTED = 'rejected'
    STATUS_CHOICES = [
        (STATUS_PENDING, 'Pending'),
        (STATUS_APPROVED, 'Approved'),
        (STATUS_REJECTED, 'Rejected'),
    ]

    uploaded_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='videos')
    title = models.CharField(max_length=200)
    description = models.TextField()
    video_file = models.FileField(upload_to='videos/')
    thumbnail = models.ImageField(upload_to='thumbnails/', blank=True, null=True)
    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name='videos',
    )
    status = models.CharField(
        max_length=10,
        choices=STATUS_CHOICES,
        default=STATUS_PENDING,
        db_index=True,
    )
    moderation_reason = models.TextField(blank=True)
    moderated_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        related_name='moderated_videos',
        null=True,
        blank=True,
    )
    moderated_at = models.DateTimeField(null=True, blank=True)
    views = models.PositiveIntegerField(default=0)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-uploaded_at']
        indexes = [
            models.Index(fields=['-uploaded_at'], name='video_upload_date_idx'),
            models.Index(fields=['category', '-views'], name='video_category_views_idx'),
            models.Index(fields=['status', '-uploaded_at'], name='video_status_upload_idx'),
        ]

    def __str__(self):
        return self.title


class VideoReport(models.Model):
    REASON_SPAM = 'spam'
    REASON_MISLEADING = 'misleading'
    REASON_INAPPROPRIATE = 'inappropriate'
    REASON_COPYRIGHT = 'copyright'
    REASON_HARASSMENT = 'harassment'
    REASON_OTHER = 'other'
    REASON_CHOICES = [
        (REASON_SPAM, 'Spam'),
        (REASON_MISLEADING, 'Misleading content'),
        (REASON_INAPPROPRIATE, 'Inappropriate content'),
        (REASON_COPYRIGHT, 'Copyright concerns'),
        (REASON_HARASSMENT, 'Harassment'),
        (REASON_OTHER, 'Other rule violations'),
    ]

    STATUS_OPEN = 'open'
    STATUS_RESOLVED = 'resolved'
    STATUS_CHOICES = [
        (STATUS_OPEN, 'Open'),
        (STATUS_RESOLVED, 'Resolved'),
    ]

    video = models.ForeignKey(
        Video,
        on_delete=models.CASCADE,
        related_name='reports',
    )
    reporter = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='video_reports',
    )
    reason = models.CharField(max_length=20, choices=REASON_CHOICES)
    details = models.TextField(blank=True, max_length=1000)
    status = models.CharField(
        max_length=10,
        choices=STATUS_CHOICES,
        default=STATUS_OPEN,
        db_index=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    resolved_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        related_name='resolved_video_reports',
        null=True,
        blank=True,
    )

    class Meta:
        ordering = ['-created_at']
        constraints = [
            models.UniqueConstraint(
                fields=['video', 'reporter'],
                name='unique_video_reporter',
            ),
        ]
        indexes = [
            models.Index(
                fields=['status', '-created_at'],
                name='video_report_status_date_idx',
            ),
        ]

    def __str__(self):
        return f'{self.get_reason_display()} report for {self.video.title}'
