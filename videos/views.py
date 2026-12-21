
from django.shortcuts import render, redirect, get_object_or_404
from django.http import HttpResponseForbidden
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db import transaction
from django.db.models import Q, F
from django.views.decorators.http import require_POST

from .forms import VideoReportForm, VideoUploadForm
from .models import Category, Video, VideoReport
from social.models import Playlist


def home(request):
    query = request.GET.get('q', '').strip()
    category = request.GET.get('category', '').strip()
    categories = Category.objects.filter(is_active=True)

    videos = Video.objects.publicly_visible().select_related(
        'uploaded_by',
        'category',
    ).order_by('-is_featured', '-uploaded_at')

    if query:
        videos = videos.filter(
            Q(title__icontains=query) |
            Q(description__icontains=query) |
            Q(category__name__icontains=query)
        )

    selected_category = categories.filter(name=category).first()
    if not selected_category:
        category = ''
    else:
        category = selected_category.name
        videos = videos.filter(category=selected_category)

    return render(request, 'videos/home.html', {
        'videos': videos,
        'query': query,
        'category': category,
        'categories': categories,
    })


@login_required(login_url='login')
def upload_video(request):
    if not request.user.is_active:
        return HttpResponseForbidden('Your account is suspended.')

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
    is_youtube = video.is_youtube
    uploaded_files = (video.video_file, video.thumbnail)

    with transaction.atomic():
        video.delete()

        def delete_files():
            for uploaded_file in uploaded_files:
                if uploaded_file.name:
                    uploaded_file.delete(save=False)

        transaction.on_commit(delete_files)

    if is_youtube:
        messages.success(
            request,
            'YouTube listing removed from Plotib. The original video was not affected.',
        )
    return redirect('profile', username=request.user.username)


def watch_video(request, video_id):
    if request.user.is_authenticated and request.user.is_superuser:
        visible_videos = Video.objects.all()
    elif request.user.is_authenticated:
        visible_videos = Video.objects.filter(
            Q(status=Video.STATUS_APPROVED, is_listed=True) |
            Q(uploaded_by=request.user)
        )
    else:
        visible_videos = Video.objects.publicly_visible()

    video = get_object_or_404(
        visible_videos.select_related(
            'uploaded_by',
            'category',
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

    recommended_videos = Video.objects.publicly_visible().filter(
        category=video.category
    ).exclude(
        id=video.id
    ).select_related(
        'uploaded_by',
        'category',
    ).order_by('-is_featured', '-views')[:10]

    playlists = []

    if request.user.is_authenticated:
        playlists = Playlist.objects.filter(
            owner=request.user
        ).order_by('-created_at')

    has_reported = False
    if request.user.is_authenticated and request.user != video.uploaded_by:
        has_reported = VideoReport.objects.filter(
            video=video,
            reporter=request.user,
        ).exists()

    video_file_available = (
        bool(video.video_file) and
        video.video_file.storage.exists(video.video_file.name)
    )

    return render(request, 'videos/watch.html', {
        'video': video,
        'video_file_available': video_file_available,
        'recommended_videos': recommended_videos,
        'playlists': playlists,
        'report_form': VideoReportForm(),
        'has_reported': has_reported,
    })


@login_required(login_url='login')
@require_POST
def report_video(request, video_id):
    if not request.user.is_active:
        return HttpResponseForbidden('Your account is suspended.')

    video = get_object_or_404(
        Video,
        id=video_id,
        status=Video.STATUS_APPROVED,
        is_listed=True,
    )
    if request.user == video.uploaded_by:
        return HttpResponseForbidden('You cannot report your own video.')

    form = VideoReportForm(request.POST)
    if not form.is_valid():
        messages.error(request, 'Choose a valid report reason and try again.')
        return redirect('watch_video', video_id=video.id)

    _, created = VideoReport.objects.get_or_create(
        video=video,
        reporter=request.user,
        defaults={
            'reason': form.cleaned_data['reason'],
            'details': form.cleaned_data['details'],
        },
    )
    if created:
        messages.success(request, 'Thank you. Your report has been submitted.')
    else:
        messages.info(request, 'You have already reported this video.')

    return redirect('watch_video', video_id=video.id)
