import mimetypes
import re
from pathlib import Path

from django.conf import settings
from django.http import Http404, HttpResponse, StreamingHttpResponse
from django.views.decorators.http import require_GET

CHUNK_SIZE = 64 * 1024
BYTE_RANGE_PATTERN = re.compile(r"bytes=(\d*)-(\d*)\Z")


def _stream_file(path, start, length):
    with path.open("rb") as media_file:
        media_file.seek(start)
        remaining = length

        while remaining:
            chunk = media_file.read(min(CHUNK_SIZE, remaining))
            if not chunk:
                break
            remaining -= len(chunk)
            yield chunk


def _range_not_satisfiable(size):
    response = HttpResponse(status=416)
    response["Accept-Ranges"] = "bytes"
    response["Content-Range"] = f"bytes */{size}"
    return response


@require_GET
def serve_media(request, path):
    media_root = Path(settings.MEDIA_ROOT).resolve()

    try:
        media_path = (media_root / path).resolve(strict=True)
        media_path.relative_to(media_root)
    except (OSError, RuntimeError, ValueError) as error:
        raise Http404 from error

    if not media_path.is_file():
        raise Http404

    size = media_path.stat().st_size
    start = 0
    end = size - 1
    status = 200
    range_header = request.headers.get("Range", "").strip()
    range_match = BYTE_RANGE_PATTERN.fullmatch(range_header)

    if range_match:
        if size == 0:
            return _range_not_satisfiable(size)

        range_start, range_end = range_match.groups()
        if not range_start:
            suffix_length = int(range_end or "0")
            if suffix_length == 0:
                return _range_not_satisfiable(size)
            start = max(size - suffix_length, 0)
        else:
            start = int(range_start)
            end = min(int(range_end), size - 1) if range_end else size - 1
            if start >= size or start > end:
                return _range_not_satisfiable(size)

        status = 206

    length = max(end - start + 1, 0)
    content_type = mimetypes.guess_type(media_path.name)[0] or "application/octet-stream"
    response = StreamingHttpResponse(
        _stream_file(media_path, start, length),
        status=status,
        content_type=content_type,
    )
    response["Accept-Ranges"] = "bytes"
    response["Content-Length"] = str(length)

    if status == 206:
        response["Content-Range"] = f"bytes {start}-{end}/{size}"

    return response
