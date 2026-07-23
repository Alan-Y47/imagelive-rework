import unittest
from http.cookies import SimpleCookie
from unittest.mock import patch

from fastapi import Request, Response
from fastapi import HTTPException

import activity_access


def request_with_cookies(**cookies):
    header = "; ".join(f"{key}={value}" for key, value in cookies.items())
    return Request({"type": "http", "method": "GET", "path": "/", "headers": [(b"cookie", header.encode())]})


class GrantStore:
    def __init__(self):
        self.grants = set()

    def query(self, _connection, sql, params=None):
        normalized = " ".join(sql.split())
        if normalized.startswith("INSERT INTO activity_access_grants"):
            self.grants.add((params[0], int(params[1])))
            return True
        if normalized.startswith("SELECT 1 FROM activity_access_grants"):
            return [(1,)] if (params[0], int(params[1])) in self.grants else []
        if normalized.startswith("SELECT activity_id FROM activity_access_grants"):
            return [(activity_id,) for digest, activity_id in self.grants if digest == params[0]]
        if normalized.startswith("SELECT auth FROM users"):
            return []
        raise AssertionError(f"Unexpected SQL in unit test: {normalized}")


class ActivityAccessTests(unittest.TestCase):
    def setUp(self):
        self.store = GrantStore()
        self.query_patch = patch.object(activity_access.mysql_queries, "query", self.store.query)
        self.query_patch.start()

    def tearDown(self):
        self.query_patch.stop()

    def test_share_grants_accumulate_for_one_browser(self):
        first = {"id": 11, "name": "first", "visibility": "unlisted", "share_token": "first-token"}
        second = {"id": 12, "name": "second", "visibility": "unlisted", "share_token": "second-token"}

        response = Response()
        self.assertTrue(activity_access.grant_activity_from_share(request_with_cookies(), response, first, "first-token"))
        cookie = SimpleCookie()
        cookie.load(response.headers["set-cookie"])
        visitor = cookie[activity_access.VISITOR_COOKIE].value
        returning_request = request_with_cookies(activity_visitor=visitor)

        self.assertTrue(activity_access.can_access_activity(returning_request, first, allow_staff=False))
        self.assertTrue(activity_access.grant_activity_from_share(returning_request, Response(), second, "second-token"))
        self.assertCountEqual(activity_access.accessible_activity_ids(returning_request), [11, 12])

    def test_wrong_share_token_does_not_grant(self):
        activity = {"id": 21, "name": "hidden", "visibility": "unlisted", "share_token": "valid-token"}
        response = Response()
        self.assertFalse(activity_access.grant_activity_from_share(request_with_cookies(), response, activity, "wrong-token"))
        self.assertNotIn("set-cookie", response.headers)
        self.assertFalse(self.store.grants)

    def test_private_overrides_an_existing_grant(self):
        activity = {"id": 31, "name": "private", "visibility": "unlisted", "share_token": "token"}
        response = Response()
        activity_access.grant_activity_from_share(request_with_cookies(), response, activity, "token")
        cookie = SimpleCookie()
        cookie.load(response.headers["set-cookie"])
        returning_request = request_with_cookies(activity_visitor=cookie[activity_access.VISITOR_COOKIE].value)

        activity["visibility"] = "private"
        self.assertFalse(activity_access.can_access_activity(returning_request, activity, allow_staff=False))

    def test_public_activity_needs_no_grant(self):
        activity = {"id": 41, "name": "public", "visibility": "public", "share_token": "unused"}
        self.assertTrue(activity_access.can_access_activity(request_with_cookies(), activity, allow_staff=False))

    def test_unapproved_photo_is_not_publicly_readable(self):
        photo = {
            "id": 51,
            "name": "public",
            "visibility": "public",
            "share_token": "unused",
            "photo_state": "justupload",
        }
        with self.assertRaises(HTTPException) as error:
            activity_access.require_photo_access(request_with_cookies(), photo)
        self.assertEqual(error.exception.status_code, 404)

        photo["photo_state"] = "approved"
        self.assertIs(activity_access.require_photo_access(request_with_cookies(), photo), photo)


if __name__ == "__main__":
    unittest.main()
