from django.shortcuts import render, redirect,get_object_or_404
from django.contrib.auth.decorators import login_required
from .forms import VideoUploadForm
from .models import Video 
from django.db.models import Q

# Create your views here.

def home(request):

    query = request.GET.get('q', '')
    category = request.GET.get('category', '')

    videos = Video.objects.select_related('uploaded_by').order_by('-uploaded_at')

    if query:
        videos = videos.filter(
            Q(title__icontains=query) |
            Q(description__icontains=query) |
            Q(category__icontains=query)
        )
    if category:
        videos = videos.filter(category=category)


    return render(request,'videos/home.html',{'videos': videos,'query': query,'category': category})
    
    
@login_required(login_url='login')
def upload_video(request):
    if request.method == 'POST':
        form = VideoUploadForm(request.POST,request.FILES)
        if form.is_valid():
            video = form.save(commit=False)
            video.uploaded_by = request.user
            video.save()
            return redirect('profile',username=request.user.username)
    else:
        form = VideoUploadForm()
    return render(request,'videos/upload.html',{'form': form})

def watch_video(request, video_id):
    video = get_object_or_404(Video, id=video_id)
    video.views += 1
    video.save(update_fields=['views'])
    return render(request,'videos/watch.html',{'video': video})