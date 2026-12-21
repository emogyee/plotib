import re
from urllib.parse import parse_qs, urlsplit

from django.core.exceptions import ValidationError


YOUTUBE_VIDEO_ID_PATTERN = re.compile(r'^[A-Za-z0-9_-]{11}$')
YOUTUBE_HOSTS = {
    'youtube.com',
    'www.youtube.com',
    'm.youtube.com',
    'youtu.be',
    'www.youtu.be',
    'youtube-nocookie.com',
    'www.youtube-nocookie.com',
}


def is_valid_youtube_video_id(video_id):
    return (
        isinstance(video_id, str)
        and bool(YOUTUBE_VIDEO_ID_PATTERN.fullmatch(video_id))
    )


def extract_youtube_video_id(url):
    if not isinstance(url, str) or not url:
        raise ValidationError('Enter a valid YouTube video URL.')

    try:
        parsed_url = urlsplit(url)
    except ValueError as error:
        raise ValidationError('Enter a valid YouTube video URL.') from error

    host = (parsed_url.hostname or '').lower()
    if (
        parsed_url.scheme not in {'http', 'https'}
        or host not in YOUTUBE_HOSTS
        or parsed_url.username
        or parsed_url.password
    ):
        raise ValidationError('Enter a supported YouTube video URL.')

    path_parts = [part for part in parsed_url.path.split('/') if part]
    video_id = ''

    if host in {'youtu.be', 'www.youtu.be'} and len(path_parts) == 1:
        video_id = path_parts[0]
    elif path_parts == ['watch']:
        video_id = parse_qs(parsed_url.query).get('v', [''])[0]
    elif len(path_parts) == 2 and path_parts[0] in {
        'embed',
        'live',
        'shorts',
        'v',
    }:
        video_id = path_parts[1]

    if not is_valid_youtube_video_id(video_id):
        raise ValidationError('Enter a valid YouTube video URL.')

    return video_id
