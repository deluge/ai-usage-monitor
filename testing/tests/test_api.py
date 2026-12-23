import json
import os
import stat

import pytest
from freezegun import freeze_time

from display_usage import api as api_module
from display_usage.api import (
    CLIENT_ID,
    TOKEN_URLS,
    USAGE_URL,
    USER_AGENT,
    ClaudeApi,
)
from display_usage.errors import CredentialsMissing, HttpError
from testing.fakes.api import FakeResponse
from testing.fakes.data import NOW, USAGE


TOKEN = {"access_token": "new-access", "refresh_token": "new-refresh", "expires_in": 7200}


def expire_token(credentials_file, expires_at=NOW):
    data = json.loads(credentials_file.read_text())
    data["claudeAiOauth"]["expiresAt"] = expires_at * 1000
    credentials_file.write_text(json.dumps(data))


class TestCredentials:
    def test_default_file_is_in_the_current_folder(self):
        api = ClaudeApi()

        assert api.credentials_file == "credentials.json"

    def test_missing_file_raises_without_request(self, tmp_path, server):
        api = ClaudeApi(credentials_file=str(tmp_path / "missing.json"))

        with pytest.raises(CredentialsMissing) as error:
            api.fetch_usage()

        assert str(error.value) == str(tmp_path / "missing.json")
        assert server.requests == []


class TestRequestJson:
    def test_get_sends_headers_and_closes(self, api, server):
        server.add(USAGE_URL, USAGE)

        assert api.request_json(USAGE_URL, headers={"X-Test": "1"}) == USAGE

        request = server.requests[0]
        assert request.method == "GET"
        assert request.data is None
        assert request.timeout == 20
        assert request.headers == {
            "Content-Type": "application/json",
            "User-Agent": USER_AGENT,
            "X-Test": "1",
        }
        assert server.sent[0].closed

    def test_post_sends_json_body(self, api, server):
        server.add(TOKEN_URLS[0], TOKEN)

        api.request_json(TOKEN_URLS[0], body={"a": 1})

        assert server.requests[0].method == "POST"
        assert server.requests[0].json() == {"a": 1}

    def test_error_status_raises_http_error(self, api, server):
        response = FakeResponse(429, text="x" * 600, headers={"Retry-After": "30"})
        server.add(USAGE_URL, response)

        with pytest.raises(HttpError) as error:
            api.request_json(USAGE_URL)

        assert (error.value.code, error.value.url) == (429, USAGE_URL)
        assert error.value.body == "x" * 500
        assert error.value.headers == {"retry-after": "30"}
        assert str(error.value) == "HTTP 429"
        assert response.closed


@freeze_time("2026-11-24 12:00:00")
class TestFetchUsage:
    def test_valid_token_is_sent(self, api, server):
        server.add(USAGE_URL, USAGE)

        assert api.fetch_usage() == USAGE

        headers = server.requests[0].headers
        assert headers["Authorization"] == "Bearer old-access"
        assert headers["anthropic-beta"] == "oauth-2025-04-20"

    def test_refreshes_expiring_token(self, api, server, credentials_file, read_credentials):
        expire_token(credentials_file, NOW + 60)
        server.add(TOKEN_URLS[0], TOKEN)
        server.add(USAGE_URL, USAGE)

        assert api.fetch_usage() == USAGE

        assert server.urls() == [TOKEN_URLS[0], USAGE_URL]
        assert server.requests[0].json() == {
            "grant_type": "refresh_token",
            "refresh_token": "old-refresh",
            "client_id": CLIENT_ID,
        }
        assert server.requests[1].headers["Authorization"] == "Bearer new-access"
        assert read_credentials() == {
            "accessToken": "new-access",
            "refreshToken": "new-refresh",
            "expiresAt": (NOW + 7200) * 1000,
        }

    def test_refresh_keeps_refresh_token_and_defaults_expiry(
        self, api, server, credentials_file, read_credentials
    ):
        expire_token(credentials_file)
        server.add(TOKEN_URLS[0], {"access_token": "new-access"})
        server.add(USAGE_URL, USAGE)

        api.fetch_usage()

        assert read_credentials() == {
            "accessToken": "new-access",
            "refreshToken": "old-refresh",
            "expiresAt": (NOW + 3600) * 1000,
        }

    def test_refreshed_credentials_are_private(self, api, server, credentials_file):
        expire_token(credentials_file)
        server.add(TOKEN_URLS[0], TOKEN)
        server.add(USAGE_URL, USAGE)

        api.fetch_usage()

        assert stat.S_IMODE(credentials_file.stat().st_mode) == 0o600
        assert not os.path.exists(f"{credentials_file}.tmp")

    def test_refresh_works_without_chmod(self, api, server, credentials_file, monkeypatch):
        # MicroPython's os has no chmod.
        monkeypatch.delattr(api_module.os, "chmod")
        expire_token(credentials_file)
        server.add(TOKEN_URLS[0], TOKEN)
        server.add(USAGE_URL, USAGE)

        assert api.fetch_usage() == USAGE

    @pytest.mark.parametrize("code", [400, 401, 403, 404, 500])
    def test_refresh_falls_back_to_next_token_url(self, api, server, credentials_file, code):
        expire_token(credentials_file)
        server.add(TOKEN_URLS[0], code)
        server.add(TOKEN_URLS[1], TOKEN)
        server.add(USAGE_URL, USAGE)

        assert api.fetch_usage() == USAGE

        assert server.urls() == [TOKEN_URLS[0], TOKEN_URLS[1], USAGE_URL]

    def test_refresh_stops_on_rate_limit(self, api, server, credentials_file):
        expire_token(credentials_file)
        server.add(TOKEN_URLS[0], 429)

        with pytest.raises(HttpError) as error:
            api.fetch_usage()

        assert error.value.code == 429
        assert server.urls() == [TOKEN_URLS[0]]

    def test_refresh_fails_everywhere_with_expired_token(
        self, api, server, credentials_file, read_credentials
    ):
        expire_token(credentials_file)
        server.add(TOKEN_URLS[0], 400)
        server.add(TOKEN_URLS[1], 400)

        with pytest.raises(HttpError) as error:
            api.fetch_usage()

        assert (error.value.code, error.value.url) == (400, TOKEN_URLS[1])
        assert USAGE_URL not in server.urls()
        assert read_credentials()["accessToken"] == "old-access"

    @pytest.mark.parametrize(
        "codes, expected",
        [((400, 404), (400, TOKEN_URLS[0])), ((404, 404), (404, TOKEN_URLS[0]))],
    )
    def test_refresh_404_does_not_hide_other_error(
        self, api, server, credentials_file, codes, expected
    ):
        expire_token(credentials_file)
        server.add(TOKEN_URLS[0], codes[0])
        server.add(TOKEN_URLS[1], codes[1])

        with pytest.raises(HttpError) as error:
            api.fetch_usage()

        assert (error.value.code, error.value.url) == expected

    def test_refresh_fails_but_token_still_valid(self, api, server, credentials_file):
        expire_token(credentials_file, NOW + 60)
        server.add(TOKEN_URLS[0], 400)
        server.add(TOKEN_URLS[1], 400)
        server.add(USAGE_URL, USAGE)

        assert api.fetch_usage() == USAGE

        assert server.requests[-1].headers["Authorization"] == "Bearer old-access"

    def test_401_refreshes_and_retries_once(self, api, server, read_credentials):
        server.add(USAGE_URL, 401, USAGE)
        server.add(TOKEN_URLS[0], TOKEN)

        assert api.fetch_usage() == USAGE

        assert server.urls() == [USAGE_URL, TOKEN_URLS[0], USAGE_URL]
        assert server.requests[-1].headers["Authorization"] == "Bearer new-access"
        assert read_credentials()["accessToken"] == "new-access"

    def test_401_twice_raises(self, api, server):
        server.add(USAGE_URL, 401, 401)
        server.add(TOKEN_URLS[0], TOKEN)

        with pytest.raises(HttpError) as error:
            api.fetch_usage()

        assert error.value.code == 401
        assert server.urls() == [USAGE_URL, TOKEN_URLS[0], USAGE_URL]

    def test_401_and_forced_refresh_fails(self, api, server):
        server.add(USAGE_URL, 401)
        server.add(TOKEN_URLS[0], 400)
        server.add(TOKEN_URLS[1], 400)

        with pytest.raises(HttpError) as error:
            api.fetch_usage()

        assert (error.value.code, error.value.url) == (400, TOKEN_URLS[1])
        assert server.urls() == [USAGE_URL, TOKEN_URLS[0], TOKEN_URLS[1]]

    @pytest.mark.parametrize("code", [403, 429, 500])
    def test_other_errors_are_not_retried(self, api, server, code):
        server.add(USAGE_URL, code)

        with pytest.raises(HttpError) as error:
            api.fetch_usage()

        assert error.value.code == code
        assert server.urls() == [USAGE_URL]
