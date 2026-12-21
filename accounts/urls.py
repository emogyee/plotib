from django.urls import path
from . import views

urlpatterns = [
    # Authentication
    path('register/', views.register, name='register'),
    path('login/', views.login_user, name='login'),
    path('logout/', views.logout_user, name='logout'),

    # Channel profiles
    path('channel/<str:username>/', views.profile, name='profile'),
    path('edit-profile/', views.edit_profile, name='edit_profile'),

    # Subscriptions
    path('channel/<str:username>/subscribe/', views.subscribe, name='subscribe'),
    path('channel/<str:username>/unsubscribe/', views.unsubscribe, name='unsubscribe'),
    path('subscriptions/', views.my_subscriptions, name='my_subscriptions'),
    path('subscribers/', views.my_subscribers, name='my_subscribers'),
]