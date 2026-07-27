"""Move legacy numeric media objects to stable opaque public object names."""

from __future__ import annotations

import mimetypes

import mysql_queries
from media_records import ensure_media_schema, new_media_token
from media_storage import (
    cover_key,
    get_media_storage,
    legacy_cover_key,
    legacy_original_key,
    legacy_thumbnail_key,
    original_key,
    thumbnail_key,
)


def unique_token() -> str:
    for _ in range(20):
        token = new_media_token()
        rows = mysql_queries.query(
            mysql_queries.connection,
            """
            SELECT 1 FROM photos WHERE media_token = %s
            UNION ALL
            SELECT 1 FROM activities WHERE cover_token = %s
            LIMIT 1
            """,
            (token, token),
        )
        if not rows:
            return token
    raise RuntimeError("Could not generate a unique media token")


def copy_object(storage, source: str, destination: str) -> bool:
    if storage.exists(destination):
        if storage.exists(source) and storage.size(source) != storage.size(destination):
            raise RuntimeError(f"Destination size mismatch: {destination}")
        return True
    if not storage.exists(source):
        return False
    content = storage.read(source)
    content_type = mimetypes.guess_type(destination)[0] or "application/octet-stream"
    storage.put(destination, content, content_type)
    if storage.size(destination) != len(content):
        raise RuntimeError(f"Copied object size mismatch: {destination}")
    return True


def migrate_photos(storage) -> int:
    rows = mysql_queries.query(
        mysql_queries.connection,
        """
        SELECT id, media_token, media_extension
        FROM photos
        ORDER BY id
        """,
    )
    migrated = 0
    for photo_id, token, recorded_extension in rows or []:
        if not token:
            token = unique_token()
            if not mysql_queries.query(
                mysql_queries.connection,
                "UPDATE photos SET media_token = %s WHERE id = %s",
                (token, photo_id),
            ):
                raise RuntimeError(f"Could not reserve media token for photo {photo_id}")

        extension = recorded_extension
        if extension not in {".jpg", ".png"}:
            extension = next(
                (
                    candidate
                    for candidate in (".jpg", ".png")
                    if storage.exists(original_key(token, candidate))
                    or storage.exists(legacy_original_key(photo_id, candidate))
                ),
                None,
            )
        if not extension:
            print(f"photo {photo_id}: no original object, skipped")
            continue

        copied_original = copy_object(
            storage,
            legacy_original_key(photo_id, extension),
            original_key(token, extension),
        )
        copied_thumbnail = copy_object(
            storage,
            legacy_thumbnail_key(photo_id),
            thumbnail_key(token),
        )
        if not copied_original:
            raise RuntimeError(f"Photo {photo_id} original could not be migrated")
        if not copied_thumbnail:
            raise RuntimeError(f"Photo {photo_id} thumbnail could not be migrated")

        mysql_queries.query(
            mysql_queries.connection,
            """
            UPDATE photos
            SET media_token = %s, media_extension = %s
            WHERE id = %s
            """,
            (token, extension, photo_id),
        )
        storage.delete(legacy_original_key(photo_id, extension))
        storage.delete(legacy_thumbnail_key(photo_id))
        migrated += 1
        print(f"photo {photo_id}: {token}{extension}")
    return migrated


def migrate_covers(storage) -> int:
    rows = mysql_queries.query(
        mysql_queries.connection,
        """
        SELECT id, name, cover_token, cover_extension
        FROM activities
        ORDER BY id
        """,
    )
    migrated = 0
    for activity_id, name, token, recorded_extension in rows or []:
        extension = recorded_extension
        if extension not in {".jpg", ".png"}:
            extension = next(
                (
                    candidate
                    for candidate in (".jpg", ".png")
                    if (token and storage.exists(cover_key(token, candidate)))
                    or storage.exists(legacy_cover_key(name, candidate))
                ),
                None,
            )
        if not extension:
            continue

        if not token:
            token = unique_token()
            if not mysql_queries.query(
                mysql_queries.connection,
                "UPDATE activities SET cover_token = %s WHERE id = %s",
                (token, activity_id),
            ):
                raise RuntimeError(
                    f"Could not reserve cover token for activity {name}"
                )
        copied = copy_object(
            storage,
            legacy_cover_key(name, extension),
            cover_key(token, extension),
        )
        if not copied:
            raise RuntimeError(f"Activity {name} cover could not be migrated")
        mysql_queries.query(
            mysql_queries.connection,
            """
            UPDATE activities
            SET cover_token = %s, cover_extension = %s
            WHERE id = %s
            """,
            (token, extension, activity_id),
        )
        storage.delete(legacy_cover_key(name, extension))
        migrated += 1
        print(f"cover {name}: {token}{extension}")
    return migrated


def main() -> None:
    mysql_queries.connect()
    ensure_media_schema()
    storage = get_media_storage()
    photo_count = migrate_photos(storage)
    cover_count = migrate_covers(storage)
    print(f"migration complete: {photo_count} photos, {cover_count} covers")


if __name__ == "__main__":
    main()
