from django.db import models
from django.contrib.auth.models import User
from videos.models import Video
from social.models import Comment

# Create your models here.

class Notification(models.Model):

    recipient = models.ForeignKey(User,on_delete=models.CASCADE,related_name='notifications')
    actor = models.ForeignKey(User,on_delete=models.SET_NULL,null=True,related_name='sent_notifications')
    video = models.ForeignKey(Video,on_delete=models.CASCADE,null=True,blank=True)
    comment = models.ForeignKey(Comment,on_delete=models.CASCADE,null=True,blank=True)
    message = models.CharField(max_length=255)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return f'Notification for {self.recipient.username}'
