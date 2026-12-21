import tempfile
from pathlib import Path

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.models import Profile
from social.models import Comment
from videos.models import Category, Video, VideoReport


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
class ControlPanelTests(TestCase):
    def setUp(self):
        self.temporary_media = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary_media.cleanup)
        self.settings_override = override_settings(
            MEDIA_ROOT=self.temporary_media.name
        )
        self.settings_override.enable()
        self.addCleanup(self.settings_override.disable)

        self.admin = User.objects.create_superuser(
            username='panel-admin',
            email='admin@example.com',
            password='test-password',
        )
        self.user = User.objects.create_user(
            username='panel-user',
            email='user@example.com',
            password='test-password',
        )
        Profile.objects.create(user=self.user, channel_name='Panel User')
        self.category = Category.objects.get_or_create(name='Panel category')[0]
        self.video = Video.objects.create(
            uploaded_by=self.user,
            title='Panel test video',
            description='Video used by control panel tests',
            category=self.category,
            video_file=SimpleUploadedFile('panel-test.mp4', b'video-data'),
        )
        self.video_path = Path(self.video.video_file.path)

    def test_control_panel_denies_regular_users(self):
        anonymous_response = self.client.get(
            reverse('control_panel:dashboard')
        )
        self.assertEqual(anonymous_response.status_code, 302)

        self.user.is_staff = True
        self.user.save(update_fields=['is_staff'])
        self.client.force_login(self.user)

        dashboard_response = self.client.get(
            reverse('control_panel:dashboard')
        )
        moderation_response = self.client.post(
            reverse(
                'control_panel:update_video_status',
                args=[self.video.id],
            ),
            {'status': Video.STATUS_APPROVED},
        )

        self.assertEqual(dashboard_response.status_code, 403)
        self.assertEqual(moderation_response.status_code, 403)
        self.video.refresh_from_db()
        self.assertEqual(self.video.status, Video.STATUS_PENDING)

    def test_superuser_can_render_control_panel_pages(self):
        self.client.force_login(self.admin)
        report = VideoReport.objects.create(
            video=self.video,
            reporter=self.user,
            reason=VideoReport.REASON_SPAM,
        )
        urls = [
            reverse('control_panel:dashboard'),
            reverse('control_panel:video_moderation'),
            reverse('control_panel:all_videos'),
            reverse('control_panel:video_detail', args=[self.video.id]),
            reverse('control_panel:users'),
            reverse('control_panel:user_detail', args=[self.user.id]),
            reverse('control_panel:comments'),
            reverse('control_panel:reports'),
            reverse('control_panel:categories'),
            reverse('control_panel:category_create'),
            reverse('control_panel:category_edit', args=[self.category.id]),
            reverse('control_panel:settings'),
        ]

        for url in urls:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)

        self.assertEqual(report.status, VideoReport.STATUS_OPEN)

    def test_admin_video_detail_handles_missing_media(self):
        stored_name = self.video.video_file.name
        self.video.video_file.storage.delete(stored_name)
        self.client.force_login(self.admin)

        response = self.client.get(
            reverse('control_panel:video_detail', args=[self.video.id])
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Video file unavailable in storage.')
        self.assertNotContains(response, f'/media/{stored_name}')

    def test_read_only_settings_do_not_expose_secret_values(self):
        self.client.force_login(self.admin)

        response = self.client.get(reverse('control_panel:settings'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'READ-ONLY CONFIGURATION')
        self.assertNotContains(response, 'local-development-key-only')

    def test_superuser_moderates_videos_with_reason(self):
        self.client.force_login(self.admin)
        url = reverse(
            'control_panel:update_video_status',
            args=[self.video.id],
        )

        rejected_response = self.client.post(
            url,
            {'status': Video.STATUS_REJECTED, 'reason': ''},
        )
        self.assertRedirects(
            rejected_response,
            reverse('control_panel:video_detail', args=[self.video.id]),
            fetch_redirect_response=False,
        )
        self.video.refresh_from_db()
        self.assertEqual(self.video.status, Video.STATUS_PENDING)

        response = self.client.post(
            url,
            {
                'status': Video.STATUS_REJECTED,
                'reason': 'Does not meet the content rules.',
            },
        )
        self.assertRedirects(
            response,
            reverse('control_panel:video_detail', args=[self.video.id]),
            fetch_redirect_response=False,
        )
        self.video.refresh_from_db()
        self.assertEqual(self.video.status, Video.STATUS_REJECTED)
        self.assertEqual(
            self.video.moderation_reason,
            'Does not meet the content rules.',
        )
        self.assertEqual(self.video.moderated_by, self.admin)

    def test_moderation_actions_require_post(self):
        self.client.force_login(self.admin)

        response = self.client.get(
            reverse(
                'control_panel:update_video_status',
                args=[self.video.id],
            )
        )

        self.assertEqual(response.status_code, 405)
        self.video.refresh_from_db()
        self.assertEqual(self.video.status, Video.STATUS_PENDING)

    def test_superuser_can_resolve_reports_and_moderate_users(self):
        report = VideoReport.objects.create(
            video=self.video,
            reporter=self.user,
            reason=VideoReport.REASON_HARASSMENT,
        )
        self.client.force_login(self.admin)

        resolve_response = self.client.post(
            reverse('control_panel:resolve_report', args=[report.id])
        )
        self.assertRedirects(
            resolve_response,
            reverse('control_panel:reports'),
            fetch_redirect_response=False,
        )
        report.refresh_from_db()
        self.assertEqual(report.status, VideoReport.STATUS_RESOLVED)
        self.assertEqual(report.resolved_by, self.admin)

        status_response = self.client.post(
            reverse(
                'control_panel:update_user_status',
                args=[self.user.id],
            ),
            {'active': 'false'},
        )
        self.assertRedirects(
            status_response,
            reverse('control_panel:user_detail', args=[self.user.id]),
            fetch_redirect_response=False,
        )
        self.user.refresh_from_db()
        self.assertFalse(self.user.is_active)

    def test_superuser_can_manage_categories(self):
        self.client.force_login(self.admin)

        create_response = self.client.post(
            reverse('control_panel:category_create'),
            {'name': 'New category', 'is_active': 'on'},
        )
        self.assertRedirects(
            create_response,
            reverse('control_panel:categories'),
            fetch_redirect_response=False,
        )
        new_category = Category.objects.get(name='New category')
        self.assertTrue(new_category.is_active)

        toggle_response = self.client.post(
            reverse('control_panel:toggle_category', args=[new_category.id])
        )
        self.assertRedirects(
            toggle_response,
            reverse('control_panel:categories'),
            fetch_redirect_response=False,
        )
        new_category.refresh_from_db()
        self.assertFalse(new_category.is_active)

    def test_admin_video_deletion_removes_database_row_and_files(self):
        self.client.force_login(self.admin)

        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(
                reverse('control_panel:delete_video', args=[self.video.id])
            )

        self.assertRedirects(
            response,
            reverse('control_panel:video_moderation'),
            fetch_redirect_response=False,
        )
        self.assertFalse(Video.objects.filter(id=self.video.id).exists())
        self.assertFalse(self.video_path.exists())

    def test_admin_comment_deletion_is_post_only(self):
        comment = Comment.objects.create(
            user=self.user,
            video=self.video,
            text='Remove this comment',
        )
        self.client.force_login(self.admin)
        url = reverse('control_panel:delete_comment', args=[comment.id])

        self.assertEqual(self.client.get(url).status_code, 405)
        self.assertTrue(Comment.objects.filter(id=comment.id).exists())

        response = self.client.post(url)
        self.assertRedirects(
            response,
            reverse('control_panel:comments'),
            fetch_redirect_response=False,
        )
        self.assertFalse(Comment.objects.filter(id=comment.id).exists())

    def test_account_deletion_removes_user_content_and_uploaded_files(self):
        profile = self.user.profile
        profile.profile_picture = SimpleUploadedFile(
            'avatar.jpg',
            b'profile-image',
        )
        profile.save(update_fields=['profile_picture'])
        profile_picture_path = Path(profile.profile_picture.path)
        self.client.force_login(self.admin)

        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(
                reverse('control_panel:delete_user', args=[self.user.id])
            )

        self.assertRedirects(
            response,
            reverse('control_panel:users'),
            fetch_redirect_response=False,
        )
        self.assertFalse(User.objects.filter(id=self.user.id).exists())
        self.assertFalse(Video.objects.filter(id=self.video.id).exists())
        self.assertFalse(self.video_path.exists())
        self.assertFalse(profile_picture_path.exists())

    def test_administrator_cannot_delete_own_account(self):
        self.client.force_login(self.admin)

        response = self.client.post(
            reverse('control_panel:delete_user', args=[self.admin.id])
        )

        self.assertRedirects(
            response,
            reverse('control_panel:user_detail', args=[self.admin.id]),
            fetch_redirect_response=False,
        )
        self.assertTrue(User.objects.filter(id=self.admin.id).exists())
