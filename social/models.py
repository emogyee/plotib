from django.db import models
from django.contrib.auth.models import User
from videos.models import Video




# Create your models here.

class Comment(models.Model):
    user = models.ForeignKey(User,on_delete=models.CASCADE)
    video = models.ForeignKey(Video,on_delete=models.CASCADE,related_name='comments')
    text = models.TextField(max_length=1000)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'{self.user.username}: {self.video.title}'

class Playlist(models.Model):

    owner = models.ForeignKey(User,on_delete=models.CASCADE,related_name='playlists')
    title = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    videos = models.ManyToManyField(Video,blank=True,related_name='playlists')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.title
