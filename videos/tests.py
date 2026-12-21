from pathlib import Path
import tempfile

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import Video


class DeleteVideoTests(TestCase):
    def setUp(self):
        self.temporary_media = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary_media.cleanup)
        self.settings_override = override_settings(
            MEDIA_ROOT=self.temporary_media.name
        )
        self.settings_override.enable()
        self.addCleanup(self.settings_override.disable)

        self.uploader = User.objects.create_user(
            username="uploader",
            password="test-password",
        )
        self.video = Video.objects.create(
            uploaded_by=self.uploader,
            title="Test video",
            description="Test description",
            video_file=SimpleUploadedFile("sample.mp4", b"video-data"),
            thumbnail=SimpleUploadedFile("sample.jpg", b"thumbnail-data"),
        )
        self.video_path = Path(self.video.video_file.path)
        self.thumbnail_path = Path(self.video.thumbnail.path)
        self.delete_url = reverse("delete_video", args=[self.video.id])

    def test_uploader_deletes_video_and_uploaded_files(self):
        self.client.force_login(self.uploader)

        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(self.delete_url)

        self.assertRedirects(
            response,
            reverse("profile", kwargs={"username": self.uploader.username}),
            fetch_redirect_response=False,
        )
        self.assertFalse(Video.objects.filter(id=self.video.id).exists())
        self.assertFalse(self.video_path.exists())
        self.assertFalse(self.thumbnail_path.exists())

    def test_other_user_cannot_delete_video(self):
        other_user = User.objects.create_user(
            username="another-user",
            password="test-password",
        )
        self.client.force_login(other_user)

        response = self.client.post(self.delete_url)

        self.assertEqual(response.status_code, 404)
        self.assertTrue(Video.objects.filter(id=self.video.id).exists())
        self.assertTrue(self.video_path.exists())
        self.assertTrue(self.thumbnail_path.exists())

    def test_delete_requires_post(self):
        self.client.force_login(self.uploader)

        response = self.client.get(self.delete_url)

        self.assertEqual(response.status_code, 405)
        self.assertTrue(Video.objects.filter(id=self.video.id).exists())
