from django.shortcuts import get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST

from videos.models import Video
from .models import Comment
# Create your views here.

@login_required(login_url='login')
@require_POST
def add_comment(request, video_id):

    video = get_object_or_404(Video, id=video_id)

    comment_text = request.POST.get('text', '').strip()

    if comment_text and len(comment_text) <= 1000:
        Comment.objects.create(user=request.user,video=video,text=comment_text)

    return redirect('watch_video', video_id=video.id)

@login_required(login_url='login')
@require_POST
def delete_comment(request, comment_id):
    comment = get_object_or_404(Comment,id=comment_id,user=request.user)
    video_id = comment.video_id
    comment.delete()
    return redirect('watch_video', video_id=video_id)