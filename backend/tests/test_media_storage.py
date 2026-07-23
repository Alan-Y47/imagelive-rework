import base64
import hashlib
import os
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

from media_storage import MediaStorage, cover_key


class MediaStorageTests(unittest.TestCase):
    def test_local_storage_round_trip(self):
        with tempfile.TemporaryDirectory() as directory:
            storage = MediaStorage({"data_root": directory, "media": {}})
            storage.put("images/7.jpg", b"photo", "image/jpeg")

            self.assertTrue(storage.exists("images/7.jpg"))
            self.assertEqual(storage.size("images/7.jpg"), 5)
            self.assertEqual(storage.local_path("images/7.jpg").read_bytes(), b"photo")

            storage.delete("images/7.jpg")
            self.assertFalse(storage.exists("images/7.jpg"))

    def test_signed_url_matches_nginx_secure_link_input(self):
        settings = {
            "data_root": "/unused",
            "media": {
                "storage_origin": "https://db.example/internal-media",
                "storage_user": "writer",
                "storage_password": "password",
                "public_origin": "https://media.example",
                "url_secret": "signing-secret",
                "private_ttl": 600,
            },
        }
        storage = MediaStorage(settings)
        with patch("media_storage.time.time", return_value=1_000):
            url = storage.public_url("images/7.jpg", private=True)

        parsed = urlparse(url)
        query = parse_qs(parsed.query)
        expected = hashlib.md5(
            b"1600/images/7.jpg private signing-secret",
            usedforsecurity=False,
        ).digest()
        token = base64.urlsafe_b64encode(expected).rstrip(b"=").decode("ascii")

        self.assertEqual(parsed.path, "/images/7.jpg")
        self.assertEqual(query["expires"], ["1600"])
        self.assertEqual(query["md5"], [token])
        self.assertEqual(query["scope"], ["private"])

    def test_cover_keys_hide_activity_names_and_are_stable(self):
        first = cover_key("有轨电车拍摄", ".jpg")
        second = cover_key("有轨电车拍摄", ".jpg")

        self.assertEqual(first, second)
        self.assertNotIn("有轨电车拍摄", first)
        self.assertTrue(first.startswith("headimages/"))


if __name__ == "__main__":
    unittest.main()
