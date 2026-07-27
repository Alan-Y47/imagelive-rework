"""Media storage shared by uploads, downloads, covers, and administration."""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
from urllib.parse import quote, urlencode

import httpx

from config import config


class MediaStorageError(RuntimeError):
    pass


PUBLIC_MEDIA_PREFIX = "public"


def original_key(media_token: str, extension: str) -> str:
    return f"{PUBLIC_MEDIA_PREFIX}/{media_token}{extension}"


def thumbnail_key(media_token: str) -> str:
    return f"{PUBLIC_MEDIA_PREFIX}/{media_token}.webp"


def cover_key(cover_token: str, extension: str) -> str:
    return f"{PUBLIC_MEDIA_PREFIX}/{cover_token}{extension}"


def legacy_original_key(photo_id: str | int, extension: str) -> str:
    return f"images/{str(photo_id).split('.')[0]}{extension}"


def legacy_thumbnail_key(photo_id: str | int) -> str:
    return f"thumbnails/{str(photo_id).split('.')[0]}.webp"


def legacy_cover_key(activity_name: str, extension: str) -> str:
    digest = hashlib.sha256(activity_name.encode("utf-8")).hexdigest()
    return f"headimages/{digest}{extension}"


class MediaStorage:
    def __init__(self, settings: dict):
        media = settings.get("media", {})
        self.local_root = Path(settings["data_root"])
        self.storage_origin = media.get("storage_origin", "").rstrip("/")
        self.public_origin = media.get("public_origin", "").rstrip("/")
        self.storage_user = media.get("storage_user", "")
        self.storage_password = media.get("storage_password", "")
        self.verify_tls = bool(media.get("verify_tls", True))
        self.timeout = float(media.get("timeout", 30))

        if self.storage_origin and not all(
            (self.public_origin, self.storage_user, self.storage_password)
        ):
            raise MediaStorageError(
                "Remote media storage requires public origin and credentials"
            )

    @property
    def remote(self) -> bool:
        return bool(self.storage_origin)

    @staticmethod
    def _clean_key(key: str) -> str:
        clean = key.strip("/")
        if not clean or any(part in {"", ".", ".."} for part in clean.split("/")):
            raise MediaStorageError("Invalid media key")
        return clean

    def local_path(self, key: str) -> Path:
        return self.local_root / self._clean_key(key)

    def _storage_url(self, key: str) -> str:
        return f"{self.storage_origin}/{quote(self._clean_key(key), safe='/')}"

    def _request(self, method: str, key: str, **kwargs) -> httpx.Response:
        try:
            return httpx.request(
                method,
                self._storage_url(key),
                auth=(self.storage_user, self.storage_password),
                verify=self.verify_tls,
                timeout=self.timeout,
                **kwargs,
            )
        except httpx.RequestError as exc:
            raise MediaStorageError(f"Media storage request failed: {exc}") from exc

    def put(self, key: str, content: bytes, content_type: str) -> None:
        if not self.remote:
            path = self.local_path(key)
            path.parent.mkdir(parents=True, exist_ok=True)
            temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
            temporary.write_bytes(content)
            temporary.replace(path)
            return

        response = self._request(
            "PUT",
            key,
            content=content,
            headers={"Content-Type": content_type},
        )
        if response.status_code not in {200, 201, 204}:
            raise MediaStorageError(
                f"Media upload failed with HTTP {response.status_code}"
            )

    def read(self, key: str) -> bytes:
        if not self.remote:
            return self.local_path(key).read_bytes()
        response = self._request("GET", key)
        if response.status_code == 404:
            raise FileNotFoundError(key)
        if response.status_code != 200:
            raise MediaStorageError(
                f"Media read failed with HTTP {response.status_code}"
            )
        return response.content

    def delete(self, key: str) -> None:
        if not self.remote:
            try:
                self.local_path(key).unlink()
            except FileNotFoundError:
                pass
            return

        response = self._request("DELETE", key)
        if response.status_code not in {200, 202, 204, 404}:
            raise MediaStorageError(
                f"Media deletion failed with HTTP {response.status_code}"
            )

    def exists(self, key: str) -> bool:
        if not self.remote:
            return self.local_path(key).is_file()
        response = self._request("HEAD", key)
        if response.status_code == 404:
            return False
        if response.status_code != 200:
            raise MediaStorageError(
                f"Media lookup failed with HTTP {response.status_code}"
            )
        return True

    def size(self, key: str) -> int:
        if not self.remote:
            return self.local_path(key).stat().st_size
        response = self._request("HEAD", key)
        if response.status_code == 404:
            raise FileNotFoundError(key)
        if response.status_code != 200:
            raise MediaStorageError(
                f"Media lookup failed with HTTP {response.status_code}"
            )
        try:
            return int(response.headers["Content-Length"])
        except (KeyError, TypeError, ValueError) as exc:
            raise MediaStorageError("Media storage did not return Content-Length") from exc

    def find_original(
        self,
        photo_id: str | int,
        media_token: str | None = None,
        media_extension: str | None = None,
    ) -> tuple[str | None, str | None]:
        extensions = [media_extension] if media_extension in {".jpg", ".png"} else []
        extensions.extend(extension for extension in (".jpg", ".png") if extension not in extensions)
        if media_token:
            for extension in extensions:
                key = original_key(media_token, extension)
                if self.exists(key):
                    return key, extension
        for extension in extensions:
            key = legacy_original_key(photo_id, extension)
            if self.exists(key):
                return key, extension
        return None, None

    def find_thumbnail(
        self,
        photo_id: str | int,
        media_token: str | None = None,
    ) -> str | None:
        if media_token:
            key = thumbnail_key(media_token)
            if self.exists(key):
                return key
        legacy_key = legacy_thumbnail_key(photo_id)
        if self.exists(legacy_key):
            return legacy_key
        return None

    def find_cover(
        self,
        activity_name: str,
        cover_token: str | None = None,
        cover_extension: str | None = None,
    ) -> str | None:
        extensions = [cover_extension] if cover_extension in {".jpg", ".png"} else []
        extensions.extend(extension for extension in (".jpg", ".png") if extension not in extensions)
        if cover_token:
            for extension in extensions:
                key = cover_key(cover_token, extension)
                if self.exists(key):
                    return key
        for extension in extensions:
            key = legacy_cover_key(activity_name, extension)
            if self.exists(key):
                return key
        return None

    def public_url(
        self,
        key: str,
        *,
        download: bool = False,
    ) -> str:
        if not self.remote:
            raise MediaStorageError("Local media does not have a public URL")

        clean = self._clean_key(key)
        prefix = f"{PUBLIC_MEDIA_PREFIX}/"
        if not clean.startswith(prefix):
            raise MediaStorageError("Legacy media objects cannot have public URLs")
        path = f"/{quote(clean.removeprefix(prefix), safe='/')}"
        query = {}
        if download:
            query["download"] = "1"
        suffix = f"?{urlencode(query)}" if query else ""
        return f"{self.public_origin}{path}{suffix}"


def get_media_storage() -> MediaStorage:
    return MediaStorage(config)
