import tempfile
import unittest
from urllib.parse import urlparse

from media_records import MEDIA_TOKEN_LENGTH, new_media_token
from media_storage import (
    MediaStorage,
    MediaStorageError,
    cover_key,
    original_key,
    thumbnail_key,
)


class MediaStorageTests(unittest.TestCase):
    def test_local_storage_round_trip(self):
        with tempfile.TemporaryDirectory() as directory:
            storage = MediaStorage({"data_root": directory, "media": {}})
            storage.put("public/AbCdEf123456.jpg", b"photo", "image/jpeg")

            self.assertTrue(storage.exists("public/AbCdEf123456.jpg"))
            self.assertEqual(storage.size("public/AbCdEf123456.jpg"), 5)
            self.assertEqual(
                storage.local_path("public/AbCdEf123456.jpg").read_bytes(),
                b"photo",
            )

            storage.delete("public/AbCdEf123456.jpg")
            self.assertFalse(storage.exists("public/AbCdEf123456.jpg"))

    def test_public_url_is_stable_and_has_no_authorization_query(self):
        settings = {
            "data_root": "/unused",
            "media": {
                "storage_origin": "https://db.example/internal-media",
                "storage_user": "writer",
                "storage_password": "password",
                "public_origin": "https://media.example",
            },
        }
        storage = MediaStorage(settings)
        first = storage.public_url("public/AbCdEf123456.jpg")
        second = storage.public_url("public/AbCdEf123456.jpg")

        parsed = urlparse(first)
        self.assertEqual(first, second)
        self.assertEqual(parsed.path, "/AbCdEf123456.jpg")
        self.assertEqual(parsed.query, "")

    def test_media_keys_are_opaque_and_flat(self):
        token = new_media_token()

        self.assertEqual(len(token), MEDIA_TOKEN_LENGTH)
        self.assertTrue(token.isalnum())
        self.assertEqual(original_key(token, ".jpg"), f"public/{token}.jpg")
        self.assertEqual(thumbnail_key(token), f"public/{token}.webp")
        self.assertEqual(cover_key(token, ".png"), f"public/{token}.png")

    def test_legacy_object_does_not_get_a_public_url(self):
        storage = MediaStorage(
            {
                "data_root": "/unused",
                "media": {
                    "storage_origin": "https://db.example/internal-media",
                    "storage_user": "writer",
                    "storage_password": "password",
                    "public_origin": "https://media.example",
                },
            }
        )

        with self.assertRaises(MediaStorageError):
            storage.public_url("images/51.jpg")


if __name__ == "__main__":
    unittest.main()
