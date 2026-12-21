from django.urls import path
from . import views

urlpatterns = [
    # Comments
    path('<int:video_id>/comment/', views.add_comment, name='add_comment'),
    path('<int:comment_id>/delete/', views.delete_comment, name='delete_comment'),

    # Playlists
    path('playlists/create/', views.create_playlist, name='create_playlist'),
    path('playlists/<int:playlist_id>/', views.playlist_detail, name='playlist_detail'),
    path('videos/<int:video_id>/add-to-playlist/', views.add_to_playlist, name='add_to_playlist'),
    path('playlists/<int:playlist_id>/remove/<int:video_id>/', views.remove_from_playlist, name='remove_from_playlist'),
    path('playlists/<int:playlist_id>/delete/', views.delete_playlist, name='delete_playlist'),
]