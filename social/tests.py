from django.test import TestCase
from django.contrib.auth.models import User
from django.urls import reverse

from accounts.models import Profile
from .models import Playlist
from videos.models import Category, Video


class PlaylistDetailPageTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            username='playlist-owner',
            password='test-password',
        )
        Profile.objects.get_or_create(
            user=self.owner,
            defaults={'channel_name': self.owner.username},
        )
        self.category, _ = Category.objects.get_or_create(name='Education')
        self.playlist = Playlist.objects.create(
            owner=self.owner,
            title='Weekend watchlist',
            description='A few videos to watch later.',
        )
        self.videos = [
            Video.objects.create(
                uploaded_by=self.owner,
                title=f'Playlist video {index}',
                description='',
                category=self.category,
                source=Video.SOURCE_YOUTUBE,
                youtube_video_id=f'abcdefghij{index}',
                status=Video.STATUS_APPROVED,
            )
            for index in (1, 2)
        ]
        self.playlist.videos.set(self.videos)
        self.client.force_login(self.owner)

    def test_owner_controls_are_integrated_without_duplicate_delete_forms(self):
        response = self.client.get(
            reverse('playlist_detail', args=[self.playlist.id])
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'playlist-header')
        delete_action = reverse('delete_playlist', args=[self.playlist.id])
        self.assertEqual(
            response.content.decode().count(f'action="{delete_action}"'),
            1,
        )
        for video in self.videos:
            remove_action = reverse(
                'remove_from_playlist',
                args=[self.playlist.id, video.id],
            )
            self.assertContains(response, f'action="{remove_action}"')

    def test_empty_playlist_has_an_empty_state_and_owner_can_delete_it(self):
        empty_playlist = Playlist.objects.create(
            owner=self.owner,
            title='Empty playlist',
        )

        response = self.client.get(
            reverse('playlist_detail', args=[empty_playlist.id])
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'playlist-empty')
        self.assertContains(
            response,
            f'action="{reverse("delete_playlist", args=[empty_playlist.id])}"',
        )


class CreatePlaylistPageTests(TestCase):
    def test_authenticated_user_gets_styled_playlist_form(self):
        user = User.objects.create_user(
            username='playlist-creator',
            password='test-password',
        )
        self.client.force_login(user)

        response = self.client.get(reverse('create_playlist'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'playlist-create-layout')
        self.assertContains(response, 'name="title"')
        self.assertContains(response, 'name="description"')
