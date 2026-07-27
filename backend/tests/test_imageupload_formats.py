import io
import os
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image
from pillow_heif import from_pillow

import imageupload


class ImageUploadFormatTests(unittest.TestCase):
    def test_hif_is_treated_as_a_heif_source(self):
        self.assertIn(".hif", imageupload.ALLOWED_EXTENSIONS)
        self.assertIn(".hif", imageupload.HEIF_EXTENSIONS)

    def test_hif_container_can_be_decoded(self):
        source = Image.new("RGB", (16, 12), "blue")
        encoded = io.BytesIO()
        from_pillow(source).save(encoded)

        decoded = Image.open(io.BytesIO(encoded.getvalue()))
        decoded.load()

        self.assertEqual(decoded.size, source.size)

    def test_hif_is_stored_as_jpeg_with_a_webp_thumbnail(self):
        image = Image.new("RGB", (16, 12), "red")
        converted = io.BytesIO()
        image.save(converted, "JPEG")

        with tempfile.TemporaryDirectory() as directory:
            image_folder = os.path.join(directory, "images")
            thumbnail_folder = os.path.join(directory, "thumbnails")
            os.makedirs(image_folder)
            os.makedirs(thumbnail_folder)

            with patch.dict(
                imageupload.config,
                {
                    "data_root": directory,
                    "imagefolder": image_folder,
                    "thumbnailfolder": thumbnail_folder,
                    "media": {},
                },
            ):
                imageupload.save_photo(
                    "AbCdEf123456",
                    image,
                    converted.getvalue(),
                    ".hif",
                )

            public_folder = os.path.join(directory, "public")
            self.assertTrue(os.path.exists(os.path.join(public_folder, "AbCdEf123456.jpg")))
            self.assertFalse(os.path.exists(os.path.join(public_folder, "AbCdEf123456.hif")))
            self.assertTrue(os.path.exists(os.path.join(public_folder, "AbCdEf123456.webp")))


if __name__ == "__main__":
    unittest.main()
