from django.shortcuts import get_object_or_404, redirect,render
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from .models import Playlist
from .forms import PlaylistForm
from videos.models import Video
from .models import Comment
from notifications.models import Notification
# Create your views here.


@login_required(login_url='login')
@require_POST
def add_comment(request, video_id):

    video = get_object_or_404(Video, id=video_id)

    comment_text = request.POST.get('text', '').strip()

    if not comment_text:
        return redirect('watch_video', video_id=video.id)

    if len(comment_text) > 1000:
        return redirect('watch_video', video_id=video.id)

    comment = Comment.objects.create(
        user=request.user,
        video=video,
        text=comment_text
    )

    if video.uploaded_by != request.user:

        Notification.objects.create(
            recipient=video.uploaded_by,
            actor=request.user,
            video=video,
            comment=comment,
            message=f'{request.user.username} commented on your video: {video.title}'
        )

    return redirect('watch_video', video_id=video.id)


   

@login_required(login_url='login')
@require_POST
def delete_comment(request, comment_id):
    comment = get_object_or_404(Comment,id=comment_id,user=request.user)
    video_id = comment.video_id
    comment.delete()
    return redirect('watch_video', video_id=video_id)


@login_required(login_url='login')
def create_playlist(request):

    if request.method == 'POST':

        form = PlaylistForm(request.POST)

        if form.is_valid():

            playlist = form.save(commit=False)

            playlist.owner = request.user

            playlist.save()

            return redirect(
                'playlist_detail',
                playlist_id=playlist.id
            )

    else:
        form = PlaylistForm()

    return render(
        request,
        'playlists/create.html',
        {'form': form}
    )

def playlist_detail(request, playlist_id):

    playlist = get_object_or_404(
        Playlist.objects.prefetch_related('videos'),
        id=playlist_id
    )

    return render(
        request,
        'playlists/detail.html',
        {'playlist': playlist}
    )

@login_required(login_url='login')
@require_POST
def add_to_playlist(request, video_id):

    video = get_object_or_404(Video, id=video_id)

    playlist_id = request.POST.get('playlist')

    playlist = get_object_or_404(
        Playlist,
        id=playlist_id,
        owner=request.user
    )

    playlist.videos.add(video)

    return redirect(
        'watch_video',
        video_id=video.id
    )



def watch_video(request, video_id):

    video = get_object_or_404(Video, id=video_id)

    video.views += 1
    video.save(update_fields=['views'])

    recommended_videos = Video.objects.filter(
        category=video.category
    ).exclude(
        id=video.id
    ).order_by('-views')[:10]

    playlists = []

    if request.user.is_authenticated:
        playlists = Playlist.objects.filter(
            owner=request.user
        )


    return render(
        request,
        'videos/watch.html',
        {
            'video': video,
            'recommended_videos': recommended_videos,
            'playlists': playlists
        }
    )
    
    
@login_required(login_url='login')
@require_POST
def remove_from_playlist(request, playlist_id, video_id):

    playlist = get_object_or_404(
        Playlist,
        id=playlist_id,
        owner=request.user
    )

    video = get_object_or_404(
        Video,
        id=video_id
    )

    playlist.videos.remove(video)

    return redirect(
        'playlist_detail',
        playlist_id=playlist.id
    )


@login_required(login_url='login')
@require_POST
def delete_playlist(request, playlist_id):

    playlist = get_object_or_404(
        Playlist,
        id=playlist_id,
        owner=request.user
    )

    playlist.delete()

    return redirect('profile', username=request.user.username)


