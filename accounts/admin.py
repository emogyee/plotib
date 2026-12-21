
from django.contrib import admin
from .models import Profile, Subscription


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'channel_name', 'created_at')
    search_fields = ('user__username', 'channel_name')
    ordering = ('-created_at',)


@admin.register(Subscription)
class SubscriptionAdmin(admin.ModelAdmin):
    list_display = ('subscriber', 'channel', 'subscribed_at')
    search_fields = ('subscriber__username', 'channel__username')
    list_filter = ('subscribed_at',)
    ordering = ('-subscribed_at',)
    list_select_related = ('subscriber', 'channel')
