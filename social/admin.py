
from django.contrib import admin
from .models import Comment, Playlist


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ('user', 'video', 'text', 'created_at')
    search_fields = ('user__username', 'video__title', 'text')
    list_filter = ('created_at',)
    ordering = ('-created_at',)
    list_select_related = ('user', 'video')
    readonly_fields = ('created_at',)
    date_hierarchy = 'created_at'


@admin.register(Playlist)
class PlaylistAdmin(admin.ModelAdmin):
    list_display = ('title', 'owner', 'created_at')
    search_fields = ('title', 'description', 'owner__username')
    list_filter = ('created_at',)
    ordering = ('-created_at',)
    list_select_related = ('owner',)
    filter_horizontal = ('videos',)
    readonly_fields = ('created_at',)
