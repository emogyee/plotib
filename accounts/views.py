
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.views.decorators.http import require_POST
from django.db import transaction

from .forms import ProfileUpdateForm
from .models import Profile, Subscription
from notifications.models import Notification
from videos.models import Video


def register(request):
    if request.method == 'POST':
        form = UserCreationForm(request.POST)

        if form.is_valid():
            with transaction.atomic():
                user = form.save()

                Profile.objects.get_or_create(
                    user=user,
                    defaults={'channel_name': user.username}
                )

            return redirect('login')

    else:
        form = UserCreationForm()

    return render(request, 'accounts/register.html', {
        'form': form
    })


def login_user(request):
    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')

        user = authenticate(
            request,
            username=username,
            password=password
        )

        if user is not None:
            login(request, user)
            return redirect('home')

        return render(request, 'accounts/login.html', {
            'error': 'Invalid username or password'
        })

    return render(request, 'accounts/login.html')


@require_POST
def logout_user(request):
    logout(request)
    return redirect('login')


@login_required(login_url='login')
def edit_profile(request):

    profile, created = Profile.objects.get_or_create(
        user=request.user,
        defaults={'channel_name': request.user.username}
    )

    if request.method == 'POST':
        form = ProfileUpdateForm(
            request.POST,
            request.FILES,
            instance=profile
        )

        if form.is_valid():
            form.save()

            return redirect(
                'profile',
                username=request.user.username
            )

    else:
        form = ProfileUpdateForm(instance=profile)

    return render(
        request,
        'profiles/edit_profile.html',
        {'form': form}
    )


def profile(request, username):

    channel_user = get_object_or_404(
        User,
        username=username
    )

    profile, created = Profile.objects.get_or_create(
        user=channel_user,
        defaults={'channel_name': channel_user.username}
    )

    is_owner = request.user.is_authenticated and request.user == channel_user
    query = request.GET.get('q', '').strip()
    if is_owner:
        videos = channel_user.videos.select_related(
            'category'
        ).order_by('-is_featured', '-uploaded_at')
    else:
        videos = Video.objects.publicly_visible().filter(
            uploaded_by=channel_user,
        ).select_related(
            'category'
        ).order_by('-is_featured', '-uploaded_at')
    video_count = videos.count()

    if query:
        videos = videos.filter(title__icontains=query)

    is_subscribed = False

    if request.user.is_authenticated:
        is_subscribed = Subscription.objects.filter(
            subscriber=request.user,
            channel=channel_user
        ).exists()

    subscriber_count = Subscription.objects.filter(
        channel=channel_user
    ).count()

    return render(
        request,
        'profiles/profile.html',
        {
            'profile': profile,
            'videos': videos,
            'video_count': video_count,
            'query': query,
            'is_owner': is_owner,
            'is_subscribed': is_subscribed,
            'subscriber_count': subscriber_count
        }
    )


@login_required(login_url='login')
@require_POST
def subscribe(request, username):

    channel = get_object_or_404(
        User,
        username=username
    )

    if request.user == channel:
        return redirect('profile', username=username)

    subscription, created = Subscription.objects.get_or_create(
        subscriber=request.user,
        channel=channel
    )

    if created:
        Notification.objects.create(
            recipient=channel,
            actor=request.user,
            message=f'{request.user.username} subscribed to your channel.'
        )

    return redirect('profile', username=username)


@login_required(login_url='login')
@require_POST
def unsubscribe(request, username):

    channel = get_object_or_404(
        User,
        username=username
    )

    Subscription.objects.filter(
        subscriber=request.user,
        channel=channel
    ).delete()

    return redirect('profile', username=username)


@login_required(login_url='login')
def my_subscriptions(request):

    subscriptions = Subscription.objects.filter(
        subscriber=request.user
    ).select_related(
        'channel'
    ).order_by('-subscribed_at')

    return render(
        request,
        'profiles/subscription.html',
        {
            'subscriptions': subscriptions
        }
    )


@login_required(login_url='login')
def my_subscribers(request):

    subscribers = Subscription.objects.filter(
        channel=request.user
    ).select_related(
        'subscriber'
    ).order_by('-subscribed_at')

    return render(
        request,
        'profiles/subscribers.html',
        {
            'subscribers': subscribers
        }
    )
