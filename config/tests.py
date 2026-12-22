from pathlib import Path
import tempfile
from unittest.mock import patch

from django.core.exceptions import ImproperlyConfigured
from django.test import SimpleTestCase, override_settings

from config.settings import (
    _debug_enabled,
    _validate_render_database,
    _validate_render_media_root,
)


class MediaServingTests(SimpleTestCase):
    def setUp(self):
        self.temporary_media = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary_media.cleanup)
        self.settings_override = override_settings(
            MEDIA_ROOT=self.temporary_media.name
        )
        self.settings_override.enable()
        self.addCleanup(self.settings_override.disable)

        self.media_file = Path(self.temporary_media.name) / "sample.mp4"
        self.media_file.write_bytes(b"0123456789")

    def test_serves_media_file(self):
        response = self.client.get("/media/sample.mp4")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Length"], "10")
        self.assertEqual(b"".join(response.streaming_content), b"0123456789")

    def test_serves_requested_byte_range(self):
        response = self.client.get(
            "/media/sample.mp4",
            HTTP_RANGE="bytes=2-5",
        )

        self.assertEqual(response.status_code, 206)
        self.assertEqual(response["Content-Range"], "bytes 2-5/10")
        self.assertEqual(response["Content-Length"], "4")
        self.assertEqual(b"".join(response.streaming_content), b"2345")

    def test_rejects_unsatisfiable_range(self):
        response = self.client.get(
            "/media/sample.mp4",
            HTTP_RANGE="bytes=20-30",
        )

        self.assertEqual(response.status_code, 416)
        self.assertEqual(response["Content-Range"], "bytes */10")

    def test_rejects_paths_outside_media_root(self):
        response = self.client.get("/media/../outside.txt")

        self.assertEqual(response.status_code, 404)


class RenderMediaConfigurationTests(SimpleTestCase):
    @patch('config.settings.Path.is_mount', return_value=True)
    def test_accepts_media_root_inside_persistent_disk(self, is_mount):
        disk_root = Path(tempfile.gettempdir()) / 'render-disk'

        _validate_render_media_root(disk_root / 'media', disk_root)

    def test_accepts_mountpoint_reported_in_linux_mountinfo(self):
        disk_root = Path(tempfile.gettempdir()) / 'render-disk'
        mountinfo = (
            f'36 25 0:30 / {disk_root.resolve()} rw,relatime '
            '- ext4 /dev/vdb rw'
        )

        with (
            patch('config.settings.Path.is_mount', return_value=False),
            patch('config.settings.Path.read_text', return_value=mountinfo),
        ):
            _validate_render_media_root(disk_root / 'media', disk_root)

    def test_accepts_escaped_mountpoint_reported_in_linux_mountinfo(self):
        disk_root = Path(tempfile.gettempdir()) / 'render disk'
        mountpoint = str(disk_root.resolve()).replace(' ', r'\040')
        mountinfo = (
            f'36 25 0:30 / {mountpoint} rw,relatime '
            '- ext4 /dev/vdb rw'
        )

        with (
            patch('config.settings.Path.is_mount', return_value=False),
            patch('config.settings.Path.read_text', return_value=mountinfo),
        ):
            _validate_render_media_root(disk_root / 'media', disk_root)

    @patch('config.settings.Path.is_mount', return_value=True)
    def test_rejects_media_root_outside_persistent_disk(self, is_mount):
        disk_root = Path(tempfile.gettempdir()) / 'render-disk'

        with self.assertRaises(ImproperlyConfigured):
            _validate_render_media_root(Path(tempfile.gettempdir()) / 'media', disk_root)

    @patch('config.settings.Path.is_mount', return_value=False)
    def test_rejects_unmounted_persistent_disk(self, is_mount):
        disk_root = Path(tempfile.gettempdir()) / 'render-disk'

        with self.assertRaises(ImproperlyConfigured):
            _validate_render_media_root(disk_root / 'media', disk_root)


class RenderDebugConfigurationTests(SimpleTestCase):
    def test_local_debug_default_is_preserved(self):
        self.assertTrue(_debug_enabled(None, None))

    def test_render_defaults_to_debug_disabled(self):
        self.assertFalse(_debug_enabled(None, 'plotib.onrender.com'))

    def test_render_rejects_debug_enabled(self):
        with self.assertRaises(ImproperlyConfigured):
            _debug_enabled('true', 'plotib.onrender.com')


class RenderDatabaseConfigurationTests(SimpleTestCase):
    def test_accepts_postgresql_on_render(self):
        _validate_render_database(
            {'ENGINE': 'django.db.backends.postgresql'},
            'plotib.onrender.com',
        )

    def test_rejects_sqlite_on_render(self):
        with self.assertRaises(ImproperlyConfigured):
            _validate_render_database(
                {'ENGINE': 'django.db.backends.sqlite3'},
                'plotib.onrender.com',
            )

    def test_allows_local_sqlite(self):
        _validate_render_database(
            {'ENGINE': 'django.db.backends.sqlite3'},
            None,
        )


@override_settings(DEBUG=False)
class NotFoundPageTests(SimpleTestCase):
    def test_unknown_url_returns_the_branded_404_page(self):
        response = self.client.get("/this-page-does-not-exist/")

        self.assertEqual(response.status_code, 404)
        self.assertTemplateUsed(response, "404.html")
        self.assertContains(response, "We couldn't find that page.", status_code=404)
        self.assertContains(response, "Return to Plotib", status_code=404)


@override_settings(DEBUG=True)
class DebugNotFoundPageTests(SimpleTestCase):
    def test_unknown_url_uses_the_branded_404_in_debug_mode(self):
        response = self.client.get('/this-page-does-not-exist/')

        self.assertEqual(response.status_code, 404)
        self.assertTemplateUsed(response, '404.html')
        self.assertContains(response, 'We couldn\'t find that page.', status_code=404)
        self.assertNotContains(
            response,
            'The current path,',
            status_code=404,
        )
