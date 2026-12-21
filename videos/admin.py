
from django.contrib import admin
from .models import Video


@admin.register(Video)
class VideoAdmin(admin.ModelAdmin):
    list_display = ('title', 'uploaded_by', 'category', 'views', 'uploaded_at')
    list_filter = ('category', 'uploaded_at')
    search_fields = ('title', 'description', 'uploaded_by__username')
    ordering = ('-uploaded_at',)
    list_select_related = ('uploaded_by',)
    readonly_fields = ('uploaded_at', 'updated_at')
    date_hierarchy = 'uploaded_at'
    list_per_page = 25
