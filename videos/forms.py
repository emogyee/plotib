
import os

from django import forms
from .models import Video


class VideoUploadForm(forms.ModelForm):
    MAX_VIDEO_SIZE = 100 * 1024 * 1024  # 100 MB

    ALLOWED_EXTENSIONS = ['.mp4', '.webm', '.mov']

    class Meta:
        model = Video
        fields = ['title', 'description', 'video_file', 'thumbnail', 'category']

        widgets = {
            'title': forms.TextInput(attrs={'placeholder': 'Enter video title'}),
            'description': forms.Textarea(attrs={'placeholder': 'Describe your video', 'rows': 4}),
        }

    def clean_video_file(self):
        video = self.cleaned_data.get('video_file')

        if video:
            extension = os.path.splitext(video.name)[1].lower()

            if extension not in self.ALLOWED_EXTENSIONS:
                raise forms.ValidationError('Unsupported video format. Use MP4, WEBM or MOV.')

            if video.size > self.MAX_VIDEO_SIZE:
                raise forms.ValidationError('Video cannot exceed 100MB.')

        return video
