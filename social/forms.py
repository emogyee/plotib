
from django import forms
from .models import Playlist


class PlaylistForm(forms.ModelForm):

    class Meta:
        model = Playlist

        fields = [
            'title',
            'description'
        ]

        widgets = {
            'title': forms.TextInput(attrs={
                'placeholder': 'Enter playlist name'
            }),

            'description': forms.Textarea(attrs={
                'placeholder': 'Describe your playlist',
                'rows': 4
            })
        }
