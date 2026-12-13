from django.shortcuts import redirect, render
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth import authenticate, login, logout
from .forms import ProfileUpdateForm
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from .models import Profile,Subscription
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_POST



# Create your views here.
def register(request):
    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            Profile.objects.create(user=user,channel_name=user.username)
            return redirect('login')
    else:
        form = UserCreationForm()
    return render(request, 'accounts/register.html', {'form': form})



def login_user(request):
    if request.method == 'POST':
        username = request.POST['username']
        password = request.POST['password']
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            return redirect('home')
        else:
            return render(request, 'accounts/login.html', {
                'error': 'Invalid username or password'
            })

    return render(request, 'accounts/login.html')

   
@login_required(login_url='login')
def home(request):
    return render(request, 'home.html')
def logout_user(request):
    logout(request)
    return redirect('login')
    
@login_required(login_url='login')
def edit_profile(request):

    profile = request.user.profile

    if request.method == 'POST':

        form = ProfileUpdateForm(request.POST,request.FILES,instance=profile)

        if form.is_valid():
            form.save()
            return redirect('profile',username=request.user.username)

    else:
        form = ProfileUpdateForm(instance=profile)

    return render(request,'profiles/edit_profile.html',{'form': form})

def profile(request, username):

    user = get_object_or_404(User, username=username)

    profile, created = Profile.objects.get_or_create(
        user=user,
        defaults={'channel_name': user.username}
    )

    videos = user.videos.all().order_by('-uploaded_at')

    is_subscribed = False

    if request.user.is_authenticated:
        is_subscribed = Subscription.objects.filter(
            subscriber=request.user,
            channel=user
        ).exists()

    subscriber_count = Subscription.objects.filter(
        channel=user
    ).count()

    return render(
        request,
        'profiles/profile.html',
        {
            'profile': profile,
            'videos': videos,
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

    Subscription.objects.get_or_create(
        subscriber=request.user,
        channel=channel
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