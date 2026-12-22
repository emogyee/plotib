from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from notifications.models import Notification
from social.models import Comment
from videos.models import Category, Video


class NotificationListTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            username='channel-owner',
            password='test-password',
        )
        self.commenter = User.objects.create_user(
            username='commenter',
            password='test-password',
        )
        category, _ = Category.objects.get_or_create(name='Education')
        self.video = Video.objects.create(
            uploaded_by=self.owner,
            title='A video with comments',
            description='',
            category=category,
            source=Video.SOURCE_YOUTUBE,
            youtube_video_id='abcdefghijk',
            status=Video.STATUS_APPROVED,
        )
        self.comment = Comment.objects.create(
            user=self.commenter,
            video=self.video,
            text='A helpful comment',
        )
        self.notification = Notification.objects.create(
            recipient=self.owner,
            actor=self.commenter,
            video=self.video,
            comment=self.comment,
            message=(
                f'{self.commenter.username} commented on your video: '
                f'{self.video.title}'
            ),
        )
        self.client.force_login(self.owner)

    def test_comment_notification_links_to_commenter_and_comment(self):
        response = self.client.get(reverse('notification_list'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            f'href="{reverse("profile", args=[self.commenter.username])}"',
        )
        self.assertContains(
            response,
            f'href="{reverse("watch_video", args=[self.video.id])}'
            f'#comment-{self.comment.id}"',
        )
        self.assertContains(response, self.comment.text)
        self.assertContains(response, 'notification-card is-unread')

    def test_comment_anchor_is_present_on_video_page(self):
        response = self.client.get(reverse('watch_video', args=[self.video.id]))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, f'id="comment-{self.comment.id}"')
        self.assertContains(
            response,
            f'href="{reverse("profile", args=[self.commenter.username])}"',
        )
