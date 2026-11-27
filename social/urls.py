from django.urls import path
from . import views

urlpatterns = [
    path('<int:video_id>/comment/',views.add_comment,name='add_comment'),
    path('<int:comment_id>/delete/',views.delete_comment,name='delete_comment'),
]
