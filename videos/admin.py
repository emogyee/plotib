
from django.contrib import admin
from .forms import VideoAdminForm
from .models import Category, Video, VideoReport


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'is_active', 'created_at', 'updated_at')
    list_filter = ('is_active',)
    search_fields = ('name',)
    ordering = ('name',)
    readonly_fields = ('created_at', 'updated_at')


@admin.register(Video)
class VideoAdmin(admin.ModelAdmin):
    form = VideoAdminForm
    list_display = (
        'title',
        'uploaded_by',
        'category',
        'get_source_display',
        'status',
        'is_featured',
        'is_listed',
        'views',
        'uploaded_at',
    )
    list_filter = (
        'source',
        'status',
        'category',
        'is_featured',
        'is_listed',
        'uploaded_at',
    )
    search_fields = ('title', 'description', 'uploaded_by__username', 'category__name')
    ordering = ('-uploaded_at',)
    list_select_related = ('uploaded_by', 'category')
    readonly_fields = ('uploaded_at', 'updated_at', 'moderated_at')
    date_hierarchy = 'uploaded_at'
    list_per_page = 25
    list_editable = ('is_featured', 'is_listed')


@admin.register(VideoReport)
class VideoReportAdmin(admin.ModelAdmin):
    list_display = ('video', 'reporter', 'reason', 'status', 'created_at')
    list_filter = ('status', 'reason', 'created_at')
    search_fields = (
        'video__title',
        'reporter__username',
        'reporter__email',
        'details',
    )
    list_select_related = ('video', 'reporter')
    readonly_fields = ('created_at',)
    date_hierarchy = 'created_at'
