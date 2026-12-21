from django.urls import path

from . import views


app_name = 'control_panel'

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('moderation/', views.video_moderation, name='video_moderation'),
    path('videos/', views.all_videos, name='all_videos'),
    path('videos/youtube/add/', views.edit_youtube_video, name='youtube_video_add'),
    path(
        'videos/<int:video_id>/youtube/edit/',
        views.edit_youtube_video,
        name='youtube_video_edit',
    ),
    path('videos/<int:video_id>/', views.video_detail, name='video_detail'),
    path(
        'videos/<int:video_id>/status/',
        views.update_video_status,
        name='update_video_status',
    ),
    path(
        'videos/<int:video_id>/delete/',
        views.delete_video,
        name='delete_video',
    ),
    path('users/', views.users_list, name='users'),
    path('users/<int:user_id>/', views.user_detail, name='user_detail'),
    path(
        'users/<int:user_id>/status/',
        views.update_user_status,
        name='update_user_status',
    ),
    path(
        'users/<int:user_id>/delete/',
        views.delete_user,
        name='delete_user',
    ),
    path('comments/', views.comments_list, name='comments'),
    path(
        'comments/<int:comment_id>/delete/',
        views.delete_comment,
        name='delete_comment',
    ),
    path('reports/', views.reports_list, name='reports'),
    path(
        'reports/<int:report_id>/resolve/',
        views.resolve_report,
        name='resolve_report',
    ),
    path('categories/', views.categories_list, name='categories'),
    path('categories/add/', views.edit_category, name='category_create'),
    path(
        'categories/<int:category_id>/edit/',
        views.edit_category,
        name='category_edit',
    ),
    path(
        'categories/<int:category_id>/toggle/',
        views.toggle_category,
        name='toggle_category',
    ),
    path('settings/', views.settings_page, name='settings'),
]
