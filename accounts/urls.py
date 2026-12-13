from django.urls import path
from . import views

urlpatterns = [
    path('register/', views.register, name='register'),
    path('login/', views.login_user, name='login'),
    path('logout/', views.logout_user, name='logout'),
    path('channel/<str:username>/', views.profile, name='profile'),
    path('edit-profile/',views.edit_profile,name='edit_profile'),
    path('channel/<str:username>/subscribe/',views.subscribe,name='subscribe'),
    path('channel/<str:username>/unsubscribe/',views.unsubscribe,name='unsubscribe'),
]