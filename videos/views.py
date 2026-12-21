
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Q, F
from django.views.decorators.http import require_POST

from .forms import VideoUploadForm
from .models import Video
from social.models import Playlist


def home(request):
    query = request.GET.get('q', '').strip()
    category = request.GET.get('category', '').strip()

    videos = Video.objects.select_related(
        'uploaded_by'
    ).order_by('-uploaded_at')

    if query:
        videos = videos.filter(
            Q(title__icontains=query) |
            Q(description__icontains=query) |
            Q(category__icontains=query)
        )

    valid_categories = dict(Video.CATEGORY_CHOICES)

    if category not in valid_categories:
        category = ''

    if category:
        videos = videos.filter(category=category)

    return render(request, 'videos/home.html', {
        'videos': videos,
        'query': query,
        'category': category,
        'categories': Video.CATEGORY_CHOICES,
    })


@login_required(login_url='login')
def upload_video(request):
    if request.method == 'POST':
        form = VideoUploadForm(request.POST, request.FILES)

        if form.is_valid():
            video = form.save(commit=False)
            video.uploaded_by = request.user
            video.save()

            return redirect('profile', username=request.user.username)

    else:
        form = VideoUploadForm()

    return render(request, 'videos/upload.html', {
        'form': form
    })


@login_required(login_url='login')
@require_POST
def delete_video(request, video_id):
    video = get_object_or_404(
        Video,
        id=video_id,
        uploaded_by=request.user
    )
    uploaded_files = (video.video_file, video.thumbnail)

    with transaction.atomic():
        video.delete()

        def delete_files():
            for uploaded_file in uploaded_files:
                if uploaded_file.name:
                    uploaded_file.delete(save=False)

        transaction.on_commit(delete_files)

    return redirect('profile', username=request.user.username)


def watch_video(request, video_id):
    video = get_object_or_404(
        Video.objects.select_related(
            'uploaded_by'
        ).prefetch_related(
            'comments__user'
        ),
        id=video_id
    )

    # Count one view per video per browser session.
    viewed_videos = request.session.get('viewed_video_ids', [])
    video_id_string = str(video.id)

    if video_id_string not in viewed_videos:
        Video.objects.filter(id=video.id).update(
            views=F('views') + 1
        )

        viewed_videos.append(video_id_string)
        request.session['viewed_video_ids'] = viewed_videos[-500:]

        video.refresh_from_db(fields=['views'])

    recommended_videos = Video.objects.filter(
        category=video.category
    ).exclude(
        id=video.id
    ).select_related(
        'uploaded_by'
    ).order_by('-views')[:10]

    playlists = []

    if request.user.is_authenticated:
        playlists = Playlist.objects.filter(
            owner=request.user
        ).order_by('-created_at')

    return render(request, 'videos/watch.html', {
        'video': video,
        'recommended_videos': recommended_videos,
        'playlists': playlists,
    })
