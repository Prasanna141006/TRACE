from io import BytesIO
from threading import Lock
from typing import Protocol

from google.api_core.exceptions import GoogleAPICallError, PreconditionFailed
from google.auth.exceptions import GoogleAuthError
from google.cloud.storage import Bucket, Client
from google.cloud.storage.exceptions import DataCorruption
from PIL import Image, ImageOps, UnidentifiedImageError

from app.core.firebase import Firebase

MAX_PHOTO_BYTES = 8 * 1024 * 1024
PHOTO_FORMATS = ("JPEG", "PNG", "WEBP")


class InvalidPhoto(ValueError):
    pass


class PhotoStorageUnavailable(RuntimeError):
    pass


class PhotoStorage(Protocol):
    @property
    def enabled(self) -> bool: ...

    def store(self, key: str, content: bytes) -> None: ...

    def read(self, key: str) -> bytes: ...


def prepare_photo(content: bytes) -> bytes:
    try:
        with Image.open(BytesIO(content), formats=PHOTO_FORMATS) as image:
            if image.width * image.height > 20_000_000 or getattr(image, "is_animated", False):
                raise InvalidPhoto("Choose a still image of at most 20 megapixels.")
            # Decode and re-encode to remove EXIF, including GPS coordinates, and other source metadata.
            photo = ImageOps.exif_transpose(image)
            photo.thumbnail((1600, 1600))
            output = BytesIO()
            photo.convert("RGB").save(output, format="JPEG", quality=85)
            return output.getvalue()
    except (Image.DecompressionBombError, OSError, UnidentifiedImageError):
        raise InvalidPhoto("Choose a valid JPEG, PNG, or WebP image.") from None


class CloudReportPhotos:
    def __init__(self, firebase: Firebase, bucket_name: str | None) -> None:
        self._firebase = firebase
        self._bucket_name = bucket_name
        self._bucket: Bucket | None = None
        self._lock = Lock()

    @property
    def enabled(self) -> bool:
        return bool(self._bucket_name)

    def _get_bucket(self) -> Bucket:
        if not self._bucket_name:
            raise PhotoStorageUnavailable
        with self._lock:
            if self._bucket is None:
                app = self._firebase.app
                client = Client(project=app.project_id, credentials=app.credential.get_credential())
                self._bucket = client.bucket(self._bucket_name)
            return self._bucket

    def store(self, key: str, content: bytes) -> None:
        try:
            self._get_bucket().blob(key).upload_from_string(
                content, content_type="image/jpeg", if_generation_match=0, timeout=15, retry=None,
            )
        except PreconditionFailed:
            # The same content-addressed object already exists after a retry or concurrent submission.
            return
        except (GoogleAPICallError, GoogleAuthError, DataCorruption):
            raise PhotoStorageUnavailable from None

    def read(self, key: str) -> bytes:
        try:
            return self._get_bucket().blob(key).download_as_bytes(timeout=15, retry=None)
        except (GoogleAPICallError, GoogleAuthError, DataCorruption):
            raise PhotoStorageUnavailable from None
