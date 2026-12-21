
import os

from django import forms
from django.core.exceptions import ValidationError
from django.db.models import Q

from .models import Category, Video, VideoReport
from .youtube import extract_youtube_video_id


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

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['category'].queryset = Category.objects.filter(is_active=True)
        self.fields['video_file'].required = True

    def clean_video_file(self):
        video = self.cleaned_data.get('video_file')

        if video:
            extension = os.path.splitext(video.name)[1].lower()

            if extension not in self.ALLOWED_EXTENSIONS:
                raise forms.ValidationError('Unsupported video format. Use MP4, WEBM or MOV.')

            if video.size > self.MAX_VIDEO_SIZE:
                raise forms.ValidationError('Video cannot exceed 100MB.')

        return video


class VideoAdminForm(forms.ModelForm):
    youtube_url = forms.URLField(
        required=False,
        label='YouTube video URL',
        help_text='Paste a YouTube watch, short, live, or embed URL.',
        widget=forms.URLInput(attrs={'placeholder': 'https://www.youtube.com/watch?v=...'}),
    )

    class Meta:
        model = Video
        fields = '__all__'
        exclude = ['youtube_video_id']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk and self.instance.is_youtube:
            self.fields['youtube_url'].initial = self.instance.youtube_url

    def clean(self):
        cleaned_data = super().clean()
        source = cleaned_data.get('source')
        original_source = self.instance.source

        if self.instance.pk and source != original_source:
            self.add_error(
                'source',
                'A video source cannot be changed after the video is created.',
            )
            return cleaned_data

        youtube_url = cleaned_data.get('youtube_url', '').strip()
        if source == Video.SOURCE_YOUTUBE:
            if not youtube_url and self.instance.is_youtube:
                youtube_url = self.instance.youtube_url
            if not youtube_url:
                self.add_error('youtube_url', 'Enter a YouTube video URL.')
                return cleaned_data

            try:
                self.instance.youtube_video_id = extract_youtube_video_id(youtube_url)
            except ValidationError as error:
                self.add_error('youtube_url', error)

            if cleaned_data.get('video_file'):
                self.add_error(
                    'video_file',
                    'YouTube videos must use the official embed, not an uploaded file.',
                )
            if cleaned_data.get('thumbnail'):
                self.add_error(
                    'thumbnail',
                    'YouTube thumbnails are generated automatically.',
                )
        else:
            if youtube_url:
                self.add_error(
                    'youtube_url',
                    'Choose YouTube embed as the source to use a YouTube URL.',
                )
            self.instance.youtube_video_id = ''

        return cleaned_data


class YouTubeVideoForm(forms.ModelForm):
    youtube_url = forms.URLField(
        label='YouTube video URL',
        help_text='Paste a YouTube watch, short, live, or embed URL.',
        widget=forms.URLInput(attrs={'placeholder': 'https://www.youtube.com/watch?v=...'}),
    )

    class Meta:
        model = Video
        fields = [
            'title',
            'youtube_url',
            'description',
            'category',
            'is_featured',
            'is_listed',
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            self.fields['youtube_url'].initial = self.instance.youtube_url
            self.fields['category'].queryset = Category.objects.filter(
                Q(is_active=True) | Q(pk=self.instance.category_id)
            )
        else:
            self.fields['category'].queryset = Category.objects.filter(is_active=True)

    def clean(self):
        cleaned_data = super().clean()
        self.instance.source = Video.SOURCE_YOUTUBE
        youtube_url = cleaned_data.get('youtube_url')
        if youtube_url:
            try:
                self._validated_youtube_video_id = extract_youtube_video_id(youtube_url)
            except ValidationError as error:
                self.add_error('youtube_url', error)
            else:
                self.instance.source = Video.SOURCE_YOUTUBE
                self.instance.youtube_video_id = self._validated_youtube_video_id
                self.instance.video_file = ''
                self.instance.thumbnail = None
        return cleaned_data

    def save(self, commit=True):
        video = super().save(commit=False)
        video.source = Video.SOURCE_YOUTUBE
        video.youtube_video_id = self._validated_youtube_video_id
        video.video_file = ''
        video.thumbnail = None
        if commit:
            video.save()
            self.save_m2m()
        return video


class VideoReportForm(forms.ModelForm):
    class Meta:
        model = VideoReport
        fields = ['reason', 'details']
        widgets = {
            'reason': forms.Select(),
            'details': forms.Textarea(
                attrs={
                    'placeholder': 'Add details to help us review this report',
                    'rows': 3,
                    'maxlength': 1000,
                }
            ),
        }
