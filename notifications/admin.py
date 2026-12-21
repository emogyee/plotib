
from django.contrib import admin
from .models import Notification


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ('recipient', 'actor', 'video', 'message', 'is_read', 'created_at')
    list_filter = ('is_read', 'created_at')
    search_fields = ('recipient__username', 'actor__username', 'message', 'video__title')
    ordering = ('-created_at',)
    list_select_related = ('recipient', 'actor', 'video')
    date_hierarchy = 'created_at'
