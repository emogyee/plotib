from io import BytesIO
from pathlib import Path
import tempfile
from urllib.parse import urlparse

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from PIL import Image


class RegistrationTests(TestCase):
    def test_registration_saves_email_address(self):
        response = self.client.post('/register/', {
            'username': 'newuser',
            'email': 'newuser@example.com',
            'password1': 'A-strong-password!2',
            'password2': 'A-strong-password!2',
        })

        self.assertRedirects(response, '/login/')
        self.assertEqual(User.objects.get(username='newuser').email, 'newuser@example.com')

    def test_registration_requires_email_address(self):
        response = self.client.post('/register/', {
            'username': 'newuser',
            'email': '',
            'password1': 'A-strong-password!2',
            'password2': 'A-strong-password!2',
        })

        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username='newuser').exists())


class ProfilePicturePersistenceTests(TestCase):
    def setUp(self):
        self.temporary_media = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary_media.cleanup)
        self.settings_override = override_settings(MEDIA_ROOT=self.temporary_media.name)
        self.settings_override.enable()
        self.addCleanup(self.settings_override.disable)

    def test_uploaded_profile_picture_is_available_on_a_later_request(self):
        user = User.objects.create_user(username='channel-owner', password='password')
        self.client.force_login(user)

        image_bytes = BytesIO()
        Image.new('RGB', (1, 1), color='red').save(image_bytes, format='PNG')
        response = self.client.post('/edit-profile/', {
            'channel_name': 'Channel Owner',
            'bio': '',
            'profile_picture': SimpleUploadedFile(
                'avatar.png',
                image_bytes.getvalue(),
                content_type='image/png',
            ),
        })

        self.assertEqual(response.status_code, 302)
        profile = user.profile
        image_path = Path(profile.profile_picture.path)
        self.assertTrue(image_path.exists())

        image_response = self.client.get(urlparse(profile.profile_picture.url).path)

        self.assertEqual(image_response.status_code, 200)
        self.assertEqual(image_response['Content-Type'], 'image/png')
        self.assertEqual(b''.join(image_response.streaming_content), image_path.read_bytes())
