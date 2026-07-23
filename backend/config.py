import os
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_ROOT = Path(os.getenv("IMAGELIVE_DATA_DIR", PROJECT_ROOT / "data"))

config = {
    "database": {
        "host": os.getenv("MYSQL_HOST", "localhost"),
        "port": int(os.getenv("MYSQL_PORT", "3306")),
        "user": os.getenv("MYSQL_USER", "imagelive"),
        "password": os.getenv("MYSQL_PASSWORD", ""),
        "database": os.getenv("MYSQL_DATABASE", "imagelive"),
    },
    "face_detector": {
        "device": os.getenv("FACE_DETECTOR_DEVICE", "gpu"),
        "providers": {
            "cpu": ["CPUExecutionProvider"],
            "gpu": [
                {
                    "device_id": 0,
                    "provider": "CUDAExecutionProvider",
                },
                "CPUExecutionProvider",
            ],
            "amd": ["ROCMExecutionProvider", "CPUExecutionProvider"],
        },
    },
    "data_root": str(DATA_ROOT),
    "imagefolder": str(DATA_ROOT / "images"),
    "headimagefolder": str(DATA_ROOT / "headimages"),
    "thumbnailfolder": str(DATA_ROOT / "thumbnails"),
    "media": {
        "storage_origin": os.getenv("MEDIA_STORAGE_ORIGIN", "").rstrip("/"),
        "storage_user": os.getenv("MEDIA_STORAGE_USER", ""),
        "storage_password": os.getenv("MEDIA_STORAGE_PASSWORD", ""),
        "public_origin": os.getenv("MEDIA_PUBLIC_ORIGIN", "").rstrip("/"),
        "url_secret": os.getenv("MEDIA_URL_SECRET", ""),
        "public_ttl": int(os.getenv("MEDIA_URL_PUBLIC_TTL", "86400")),
        "private_ttl": int(os.getenv("MEDIA_URL_PRIVATE_TTL", "600")),
        "verify_tls": os.getenv("MEDIA_STORAGE_VERIFY_TLS", "true").lower()
        in {"1", "true", "yes"},
        "timeout": float(os.getenv("MEDIA_STORAGE_TIMEOUT", "30")),
    },
    "domain": os.getenv("COOKIE_DOMAIN", "image.alany47.com"),
    "cookie_secure": os.getenv(
        "COOKIE_SECURE",
        str(os.getenv("BACKEND_ORIGIN", "https://image.alany47.com/api").startswith("https://")),
    ).lower() in {"1", "true", "yes"},
    "auth_secret": os.getenv("AUTH_SECRET", ""),
    "location": os.getenv(
        "BACKEND_ORIGIN", "https://image.alany47.com/api"
    ).rstrip("/"),
    "frontlocation": os.getenv(
        "FRONTEND_ORIGIN", "https://image.alany47.com"
    ).rstrip("/"),
    "frontlocation2": os.getenv(
        "FRONTEND_ORIGIN_2", "https://localhost"
    ).rstrip("/"),
    "frontlocation3": os.getenv("FRONTEND_ORIGIN_3", "").rstrip("/"),
}
