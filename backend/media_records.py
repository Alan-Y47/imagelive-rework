"""Persistent opaque identifiers for publicly cacheable media objects."""

from __future__ import annotations

import secrets
import string

import mysql_queries


MEDIA_TOKEN_LENGTH = 12
MEDIA_TOKEN_ALPHABET = string.ascii_letters + string.digits


def new_media_token() -> str:
    """Return a URL-safe, non-sequential media basename."""
    return "".join(
        secrets.choice(MEDIA_TOKEN_ALPHABET) for _ in range(MEDIA_TOKEN_LENGTH)
    )


def ensure_media_schema() -> None:
    """Add opaque media metadata without rebuilding existing production tables."""
    photo_columns = mysql_queries.query(
        mysql_queries.connection,
        """
        SELECT COLUMN_NAME
        FROM information_schema.COLUMNS
        WHERE TABLE_SCHEMA = DATABASE()
          AND TABLE_NAME = 'photos'
          AND COLUMN_NAME IN ('media_token', 'media_extension')
        """,
    )
    photo_column_names = {row[0] for row in (photo_columns or [])}
    if "media_token" not in photo_column_names:
        mysql_queries.query(
            mysql_queries.connection,
            """
            ALTER TABLE photos
            ADD COLUMN media_token CHAR(12)
                CHARACTER SET ascii COLLATE ascii_bin NULL AFTER reviewer
            """,
        )
    if "media_extension" not in photo_column_names:
        mysql_queries.query(
            mysql_queries.connection,
            """
            ALTER TABLE photos
            ADD COLUMN media_extension VARCHAR(5)
                CHARACTER SET ascii COLLATE ascii_bin NULL AFTER media_token
            """,
        )

    photo_indexes = mysql_queries.query(
        mysql_queries.connection,
        """
        SELECT INDEX_NAME
        FROM information_schema.STATISTICS
        WHERE TABLE_SCHEMA = DATABASE()
          AND TABLE_NAME = 'photos'
          AND INDEX_NAME = 'uq_photos_media_token'
        """,
    )
    if not photo_indexes:
        mysql_queries.query(
            mysql_queries.connection,
            "ALTER TABLE photos ADD UNIQUE KEY uq_photos_media_token (media_token)",
        )

    activity_columns = mysql_queries.query(
        mysql_queries.connection,
        """
        SELECT COLUMN_NAME
        FROM information_schema.COLUMNS
        WHERE TABLE_SCHEMA = DATABASE()
          AND TABLE_NAME = 'activities'
          AND COLUMN_NAME IN ('cover_token', 'cover_extension')
        """,
    )
    activity_column_names = {row[0] for row in (activity_columns or [])}
    if "cover_token" not in activity_column_names:
        mysql_queries.query(
            mysql_queries.connection,
            """
            ALTER TABLE activities
            ADD COLUMN cover_token CHAR(12)
                CHARACTER SET ascii COLLATE ascii_bin NULL AFTER share_token
            """,
        )
    if "cover_extension" not in activity_column_names:
        mysql_queries.query(
            mysql_queries.connection,
            """
            ALTER TABLE activities
            ADD COLUMN cover_extension VARCHAR(5)
                CHARACTER SET ascii COLLATE ascii_bin NULL AFTER cover_token
            """,
        )

    cover_indexes = mysql_queries.query(
        mysql_queries.connection,
        """
        SELECT INDEX_NAME
        FROM information_schema.STATISTICS
        WHERE TABLE_SCHEMA = DATABASE()
          AND TABLE_NAME = 'activities'
          AND INDEX_NAME = 'uq_activities_cover_token'
        """,
    )
    if not cover_indexes:
        mysql_queries.query(
            mysql_queries.connection,
            "ALTER TABLE activities ADD UNIQUE KEY uq_activities_cover_token (cover_token)",
        )


def get_photo_media(photo_id: str | int) -> dict | None:
    rows = mysql_queries.query(
        mysql_queries.connection,
        """
        SELECT media_token, media_extension
        FROM photos
        WHERE id = %s
        LIMIT 1
        """,
        (str(photo_id).split(".")[0],),
    )
    if not rows:
        return None
    token, extension = rows[0]
    return {"media_token": token, "media_extension": extension}

