from pathlib import Path
import tempfile

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import RequestFactory, SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from accounts.models import Profile
from .forms import VideoAdminForm, VideoUploadForm
from .models import Category, Video, VideoReport
from .youtube import extract_youtube_video_id
from social.models import Comment, Playlist
from social.views import add_comment
from .views import upload_video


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
        self.category, _ = Category.objects.get_or_create(name="Other")
        self.video = Video.objects.create(
            uploaded_by=self.uploader,
            title="Test video",
            description="Test description",
            category=self.category,
            video_file=SimpleUploadedFile("sample.mp4", b"video-data"),
            thumbnail=SimpleUploadedFile("sample.jpg", b"thumbnail-data"),
        )
        self.video_path = Path(self.video.video_file.path)
        self.thumbnail_path = Path(self.video.thumbnail.path)
        self.delete_url = reverse("delete_video", args=[self.video.id])

    def test_new_video_defaults_to_pending(self):
        self.assertEqual(self.video.status, Video.STATUS_PENDING)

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


@override_settings(
    STORAGES={
        'default': {
            'BACKEND': 'django.core.files.storage.FileSystemStorage',
        },
        'staticfiles': {
            'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage',
        },
    }
)
class VideoCategoryTests(TestCase):
    def setUp(self):
        self.uploader = User.objects.create_user(
            username="category-uploader",
            password="test-password",
        )
        Profile.objects.create(
            user=self.uploader,
            channel_name=self.uploader.username,
        )
        self.active_category, _ = Category.objects.get_or_create(name="Gaming")
        self.inactive_category = Category.objects.create(
            name="Archived",
            is_active=False,
        )
        self.video = Video.objects.create(
            uploaded_by=self.uploader,
            title="Gaming video",
            description="Test description",
            category=self.active_category,
            video_file=SimpleUploadedFile("gaming.mp4", b"video-data"),
            status=Video.STATUS_APPROVED,
        )
        self.inactive_video = Video.objects.create(
            uploaded_by=self.uploader,
            title="Archived video",
            description="Test description",
            category=self.inactive_category,
            video_file=SimpleUploadedFile("archived.mp4", b"video-data"),
        )

    def test_home_category_filter_uses_active_database_categories(self):
        response = self.client.get(
            reverse("home"),
            {"category": self.active_category.name},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context["videos"]), [self.video])
        self.assertContains(response, self.active_category.name)
        self.assertNotContains(response, self.inactive_category.name)

    def test_upload_form_only_offers_active_categories(self):
        form_categories = VideoUploadForm().fields["category"].queryset

        self.assertIn(self.active_category, form_categories)
        self.assertNotIn(self.inactive_category, form_categories)
        self.assertTrue(VideoUploadForm().fields["video_file"].required)


@override_settings(
    STORAGES={
        'default': {
            'BACKEND': 'django.core.files.storage.FileSystemStorage',
        },
        'staticfiles': {
            'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage',
        },
    }
)
class VideoModerationVisibilityTests(TestCase):
    def setUp(self):
        self.temporary_media = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary_media.cleanup)
        self.settings_override = override_settings(
            MEDIA_ROOT=self.temporary_media.name
        )
        self.settings_override.enable()
        self.addCleanup(self.settings_override.disable)

        self.uploader = User.objects.create_user(
            username='moderation-uploader',
            password='test-password',
        )
        self.viewer = User.objects.create_user(
            username='moderation-viewer',
            password='test-password',
        )
        for user in (self.uploader, self.viewer):
            Profile.objects.create(user=user, channel_name=user.username)

        self.category = Category.objects.get_or_create(name='Moderation tests')[0]
        self.approved_video = self.create_video('approved', Video.STATUS_APPROVED)
        self.pending_video = self.create_video('pending', Video.STATUS_PENDING)
        self.rejected_video = self.create_video('rejected', Video.STATUS_REJECTED)

    def create_video(self, slug, status):
        return Video.objects.create(
            uploaded_by=self.uploader,
            title=f'{slug.title()} video',
            description='Test description',
            category=self.category,
            status=status,
            video_file=SimpleUploadedFile(f'{slug}.mp4', b'video-data'),
        )

    def test_public_home_only_lists_approved_videos(self):
        response = self.client.get(reverse('home'), {'q': 'video'})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            list(response.context['videos']),
            [self.approved_video],
        )

    def test_only_uploader_sees_unapproved_videos_on_channel(self):
        self.client.force_login(self.uploader)
        owner_response = self.client.get(
            reverse('profile', args=[self.uploader.username])
        )
        self.assertSetEqual(
            {video.status for video in owner_response.context['videos']},
            {Video.STATUS_APPROVED, Video.STATUS_PENDING, Video.STATUS_REJECTED},
        )
        self.assertContains(owner_response, 'Pending')
        self.assertContains(owner_response, 'Rejected')

        self.client.force_login(self.viewer)
        public_response = self.client.get(
            reverse('profile', args=[self.uploader.username])
        )
        self.assertEqual(
            list(public_response.context['videos']),
            [self.approved_video],
        )

    def test_watch_and_recommendations_respect_approval(self):
        self.assertEqual(
            self.client.get(
                reverse('watch_video', args=[self.pending_video.id])
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.get(
                reverse('watch_video', args=[self.rejected_video.id])
            ).status_code,
            404,
        )

        self.client.force_login(self.uploader)
        owner_response = self.client.get(
            reverse('watch_video', args=[self.pending_video.id])
        )
        self.assertEqual(owner_response.status_code, 200)
        self.assertContains(owner_response, 'Pending')
        self.assertNotContains(owner_response, 'Submit report')

        public_response = self.client.get(
            reverse('watch_video', args=[self.approved_video.id])
        )
        self.assertEqual(public_response.status_code, 200)
        self.assertEqual(
            list(public_response.context['recommended_videos']),
            [],
        )

    def test_watch_page_handles_a_missing_video_file_without_requesting_it(self):
        stored_name = self.approved_video.video_file.name
        self.approved_video.video_file.storage.delete(stored_name)

        response = self.client.get(
            reverse('watch_video', args=[self.approved_video.id])
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'This video is currently unavailable.')
        self.assertNotContains(response, f'/media/{stored_name}')

    def test_playlist_hides_unapproved_videos_from_visitors(self):
        playlist = Playlist.objects.create(
            owner=self.uploader,
            title='Mixed moderation statuses',
        )
        playlist.videos.add(
            self.approved_video,
            self.pending_video,
            self.rejected_video,
        )
        url = reverse('playlist_detail', args=[playlist.id])

        public_response = self.client.get(url)
        self.assertEqual(
            list(public_response.context['videos']),
            [self.approved_video],
        )

        self.client.force_login(self.uploader)
        owner_response = self.client.get(url)
        self.assertSetEqual(
            {video.status for video in owner_response.context['videos']},
            {Video.STATUS_APPROVED, Video.STATUS_PENDING, Video.STATUS_REJECTED},
        )

    def test_report_is_authenticated_and_unique_per_user_and_video(self):
        url = reverse('report_video', args=[self.approved_video.id])
        payload = {'reason': VideoReport.REASON_SPAM, 'details': 'Repeated spam'}

        self.assertEqual(self.client.post(url, payload).status_code, 302)
        self.client.force_login(self.viewer)

        self.assertRedirects(
            self.client.post(url, payload),
            reverse('watch_video', args=[self.approved_video.id]),
            fetch_redirect_response=False,
        )
        self.client.post(url, payload)

        self.assertEqual(
            VideoReport.objects.filter(
                reporter=self.viewer,
                video=self.approved_video,
            ).count(),
            1,
        )

    def test_uploader_cannot_report_own_video(self):
        self.client.force_login(self.uploader)

        response = self.client.post(
            reverse('report_video', args=[self.approved_video.id]),
            {'reason': VideoReport.REASON_OTHER},
        )

        self.assertEqual(response.status_code, 403)
        self.assertFalse(VideoReport.objects.exists())

    def test_suspended_user_cannot_upload_or_comment(self):
        self.uploader.is_active = False
        self.uploader.save(update_fields=['is_active'])
        request_factory = RequestFactory()

        upload_request = request_factory.get(reverse('upload_video'))
        upload_request.user = self.uploader
        self.assertEqual(upload_video(upload_request).status_code, 403)

        comment_request = request_factory.post(
            reverse('add_comment', args=[self.approved_video.id]),
            {'text': 'Suspended account comment'},
        )
        comment_request.user = self.uploader
        self.assertEqual(
            add_comment(comment_request, self.approved_video.id).status_code,
            403,
        )
        self.assertFalse(Comment.objects.exists())

    def test_unapproved_video_cannot_receive_comments(self):
        self.client.force_login(self.viewer)

        response = self.client.post(
            reverse('add_comment', args=[self.pending_video.id]),
            {'text': 'Comment on pending video'},
        )

        self.assertEqual(response.status_code, 404)
        self.assertFalse(Comment.objects.exists())


class YouTubeURLTests(SimpleTestCase):
    def test_extracts_supported_youtube_url_formats(self):
        urls = [
            'https://www.youtube.com/watch?v=dQw4w9WgXcQ',
            'https://youtu.be/dQw4w9WgXcQ?si=share-token',
            'https://m.youtube.com/shorts/dQw4w9WgXcQ',
            'https://www.youtube.com/live/dQw4w9WgXcQ',
            'https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ',
        ]

        for url in urls:
            with self.subTest(url=url):
                self.assertEqual(
                    extract_youtube_video_id(url),
                    'dQw4w9WgXcQ',
                )

    def test_rejects_unsupported_hosts_and_invalid_video_ids(self):
        for url in (
            'https://example.com/watch?v=dQw4w9WgXcQ',
            'https://www.youtube.com/watch?v=bad!video',
            'javascript:alert(1)',
            '',
        ):
            with self.subTest(url=url):
                with self.assertRaises(ValidationError):
                    extract_youtube_video_id(url)


@override_settings(
    STORAGES={
        'default': {
            'BACKEND': 'django.core.files.storage.FileSystemStorage',
        },
        'staticfiles': {
            'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage',
        },
    }
)
class YouTubeVideoTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            username='youtube-admin',
            email='youtube-admin@example.com',
            password='test-password',
        )
        self.viewer = User.objects.create_user(
            username='youtube-viewer',
            password='test-password',
        )
        Profile.objects.create(user=self.admin, channel_name='Plotib')
        Profile.objects.create(user=self.viewer, channel_name='Viewer')
        self.category = Category.objects.get_or_create(name='YouTube tests')[0]
        self.video = Video.objects.create(
            uploaded_by=self.admin,
            title='Curated YouTube video',
            description='Hosted on YouTube.',
            category=self.category,
            status=Video.STATUS_APPROVED,
            source=Video.SOURCE_YOUTUBE,
            youtube_video_id='dQw4w9WgXcQ',
            is_featured=True,
        )
        self.hidden_video = Video.objects.create(
            uploaded_by=self.admin,
            title='Hidden YouTube video',
            description='Not publicly listed.',
            category=self.category,
            status=Video.STATUS_APPROVED,
            source=Video.SOURCE_YOUTUBE,
            youtube_video_id='M7lc1UVf-VE',
            is_listed=False,
        )

    def test_youtube_video_appears_in_search_and_uses_generated_thumbnail(self):
        response = self.client.get(reverse('home'), {'q': 'Curated YouTube'})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context['videos']), [self.video])
        self.assertContains(
            response,
            'https://i.ytimg.com/vi/dQw4w9WgXcQ/hqdefault.jpg',
        )

    def test_featured_youtube_videos_are_prioritized_in_the_feed(self):
        recent_video = Video.objects.create(
            uploaded_by=self.admin,
            title='Recent YouTube video',
            description='Another public video.',
            category=self.category,
            status=Video.STATUS_APPROVED,
            source=Video.SOURCE_YOUTUBE,
            youtube_video_id='M7lc1UVf-VE',
        )

        response = self.client.get(reverse('home'))

        self.assertEqual(
            list(response.context['videos'])[:2],
            [self.video, recent_video],
        )

    def test_watch_page_uses_privacy_enhanced_embed_and_fallback_link(self):
        response = self.client.get(
            reverse('watch_video', args=[self.video.id])
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            'https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ',
        )
        self.assertContains(
            response,
            'https://www.youtube.com/watch?v=dQw4w9WgXcQ',
        )
        self.assertNotContains(response, 'download')

    def test_hidden_youtube_video_is_not_public_but_admin_can_preview_it(self):
        self.assertNotIn(
            self.hidden_video,
            self.client.get(reverse('home')).context['videos'],
        )
        self.assertEqual(
            self.client.get(
                reverse('watch_video', args=[self.hidden_video.id])
            ).status_code,
            404,
        )

        self.client.force_login(self.viewer)
        self.assertEqual(
            self.client.get(
                reverse('watch_video', args=[self.hidden_video.id])
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.post(
                reverse('add_comment', args=[self.hidden_video.id]),
                {'text': 'This should not be posted.'},
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.post(
                reverse('report_video', args=[self.hidden_video.id]),
                {'reason': VideoReport.REASON_SPAM},
            ).status_code,
            404,
        )

        self.client.force_login(self.admin)
        self.assertEqual(
            self.client.get(
                reverse('watch_video', args=[self.hidden_video.id])
            ).status_code,
            200,
        )

    def test_admin_can_add_youtube_url_without_uploading_video(self):
        self.client.force_login(self.admin)
        add_url = reverse('admin:videos_video_add')
        form_response = self.client.get(add_url, {'source': 'youtube'})

        self.assertEqual(form_response.status_code, 200)
        self.assertContains(form_response, 'YouTube video URL')

        response = self.client.post(
            add_url,
            {
                'uploaded_by': self.admin.id,
                'title': 'Added through Django admin',
                'description': 'Curated external video.',
                'source': Video.SOURCE_YOUTUBE,
                'youtube_url': 'https://youtu.be/dQw4w9WgXcQ',
                'video_file': '',
                'thumbnail': '',
                'category': self.category.id,
                'status': Video.STATUS_APPROVED,
                'moderation_reason': '',
                'moderated_by': '',
                'is_featured': 'on',
                'is_listed': 'on',
                'views': '0',
                '_save': 'Save',
            },
        )

        self.assertEqual(response.status_code, 302)
        added_video = Video.objects.get(title='Added through Django admin')
        self.assertEqual(added_video.youtube_video_id, 'dQw4w9WgXcQ')
        self.assertEqual(added_video.source, Video.SOURCE_YOUTUBE)
        self.assertFalse(added_video.video_file.name)
        self.assertTrue(added_video.is_featured)
