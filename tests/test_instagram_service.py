"""Unit tests for the Instagram service's Facebook Login defaults, Page IG user
ID resolution, Instagram Audio API search/attachment, typed exceptions,
configurable API version/base URL, and read-only preflight check. `requests` is
fully mocked - no real network request is ever made (see conftest.py's autouse
`no_real_network` fixture, which would fail the test if one slipped through).
"""

import json
import subprocess
from pathlib import Path

import pytest
import requests

from src.services.instagram import (
    AudioConfiguration,
    AudioTrack,
    DEFAULT_API_VERSION,
    DEFAULT_GRAPH_BASE_URL,
    FACEBOOK_GRAPH_BASE_URL,
    INSTAGRAM_LOGIN_GRAPH_BASE_URL,
    InstagramAudioError,
    InstagramAuthError,
    InstagramContainerError,
    InstagramMediaPublishError,
    InstagramPublishError,
    InstagramService,
    InstagramUnsupportedFeatureError,
    PublishResult,
    sanitize_error_text,
)
from src.utils.config_loader import Config


class FakeResponse:
    def __init__(self, status_code=200, json_data=None, text_data="", content_type="application/json", json_error=False):
        self.status_code = status_code
        self._json = json_data
        self.text = text_data
        self.headers = {"content-type": content_type}
        self._json_error = json_error

    @property
    def ok(self):
        return 200 <= self.status_code < 300

    def json(self):
        if self._json_error:
            raise ValueError("malformed json")
        return self._json


class TestConfigurableVersionAndBaseUrl:
    def test_default_version_is_not_the_expired_v19(self):
        assert DEFAULT_API_VERSION != "v19.0"

    def test_default_graph_base_url_is_facebook_login(self):
        assert DEFAULT_GRAPH_BASE_URL == "https://graph.facebook.com"
        assert FACEBOOK_GRAPH_BASE_URL == "https://graph.facebook.com"
        assert INSTAGRAM_LOGIN_GRAPH_BASE_URL == "https://graph.instagram.com"
        svc = InstagramService(user_id="123", access_token="tok")
        assert svc.graph_base_url == "https://graph.facebook.com"
        assert svc.base_url == f"https://graph.facebook.com/{DEFAULT_API_VERSION}"
        assert svc.is_instagram_login is False

    def test_base_url_uses_configured_version_and_host(self):
        svc = InstagramService(
            user_id="123", access_token="secret-token",
            api_version="v99.0", graph_base_url="https://custom.graph.example.com"
        )
        assert svc.base_url == "https://custom.graph.example.com/v99.0"
        assert svc.is_instagram_login is False

    def test_from_config_reads_page_id_and_coerces_numeric_ids(self, monkeypatch):
        fake_cfg = Config({
            "instagram": {
                "user_id": 17841400000000001,
                "page_id": 9876543210,
                "access_token": "tok-123",
                "api_version": "v23.0",
                "graph_base_url": "https://graph.facebook.com/",
            }
        })
        monkeypatch.setattr("src.services.instagram.get_config_instance", lambda: fake_cfg)

        svc = InstagramService.from_config()
        assert svc.user_id == "17841400000000001"
        assert svc.page_id == "9876543210"
        assert svc.access_token == "tok-123"
        assert svc.api_version == "v23.0"
        assert svc.graph_base_url == "https://graph.facebook.com"
        assert svc.base_url == "https://graph.facebook.com/v23.0"

    def test_services_package_lazy_exports_audio_types(self):
        import src.services as services_pkg
        from src.services import AudioConfiguration as ExportedConfig
        from src.services import AudioTrack as ExportedTrack

        assert ExportedConfig is AudioConfiguration
        assert ExportedTrack is AudioTrack
        assert "AudioConfiguration" in dir(services_pkg)
        assert "AudioTrack" in dir(services_pkg)


class TestLegacyInstagramLoginHost:
    def test_legacy_instagram_login_plain_preflight_and_container_still_work(self, monkeypatch):
        svc = InstagramService(
            user_id="123",
            access_token="tok",
            graph_base_url="https://graph.instagram.com",
        )
        assert svc.is_instagram_login is True

        captured = {}

        def fake_get(url, params=None, timeout=None):
            captured["get_url"] = url
            return FakeResponse(200, json_data={"id": "123", "username": "legacy_user"})

        def fake_post(url, data=None, timeout=None):
            captured["post_url"] = url
            captured["post_data"] = data
            return FakeResponse(200, json_data={"id": "container-legacy"})

        monkeypatch.setattr("src.services.instagram.requests.get", fake_get)
        monkeypatch.setattr("src.services.instagram.requests.post", fake_post)

        info = svc.preflight_check()
        assert info["username"] == "legacy_user"
        assert captured["get_url"] == f"https://graph.instagram.com/{DEFAULT_API_VERSION}/123"

        cid = svc.create_container("https://example.com/v.mp4", "caption")
        assert cid == "container-legacy"
        assert captured["post_url"] == f"https://graph.instagram.com/{DEFAULT_API_VERSION}/123/media"
        assert "audio_configuration" not in captured["post_data"]

    def test_facebook_login_only_operations_fail_fast_on_graph_instagram_com(self, monkeypatch):
        svc = InstagramService(
            user_id="123",
            access_token="tok",
            graph_base_url="https://graph.instagram.com",
            page_id="page-1",
        )

        def forbid_http(*args, **kwargs):
            raise AssertionError("must not issue HTTP request for unsupported Instagram Login feature")

        monkeypatch.setattr("src.services.instagram.requests.get", forbid_http)
        monkeypatch.setattr("src.services.instagram.requests.post", forbid_http)

        with pytest.raises(InstagramUnsupportedFeatureError) as exc_resolve:
            svc.resolve_ig_user_id_from_page()
        assert isinstance(exc_resolve.value, InstagramPublishError)
        assert "graph.facebook.com" in str(exc_resolve.value)

        with pytest.raises(InstagramUnsupportedFeatureError) as exc_audio:
            svc.search_audio("phonk")
        assert isinstance(exc_audio.value, InstagramPublishError)
        assert "graph.facebook.com" in str(exc_audio.value)

        with pytest.raises(InstagramUnsupportedFeatureError):
            svc.create_container(
                "https://example.com/v.mp4",
                "caption",
                audio_configuration={"audio_id": "999", "audio_volume": 80, "video_volume": 20},
            )

        with pytest.raises(InstagramUnsupportedFeatureError):
            svc.publish_reel(
                "https://example.com/v.mp4",
                "caption",
                audio_configuration=AudioConfiguration(audio_id="999"),
            )


class TestSanitization:
    def test_sanitize_error_text_strips_access_token(self):
        raw = "Publish failed (400): {'error': {'access_token': 'EAABsecret123'}}"
        cleaned = sanitize_error_text(raw)
        assert "EAABsecret123" not in cleaned
        assert "REDACTED" in cleaned

    def test_sanitize_error_text_strips_query_string_token(self):
        raw = "GET https://graph.instagram.com/v22.0/123?access_token=EAAB_secret&fields=id failed"
        cleaned = sanitize_error_text(raw)
        assert "EAAB_secret" not in cleaned


class TestPageIgUserResolution:
    def test_resolve_via_explicit_page_id_caches_user_id(self, monkeypatch):
        svc = InstagramService(user_id=None, access_token="EAAB_SECRET", page_id="page-42")
        calls = []

        def fake_get(url, params=None, timeout=None):
            calls.append((url, params))
            assert "EAAB_SECRET" not in url
            return FakeResponse(
                200,
                json_data={"id": "page-42", "instagram_business_account": {"id": "17841400999"}},
            )

        monkeypatch.setattr("src.services.instagram.requests.get", fake_get)

        resolved = svc.resolve_ig_user_id_from_page()
        assert resolved == "17841400999"
        assert svc.user_id == "17841400999"
        assert len(calls) == 1
        assert calls[0][0] == f"https://graph.facebook.com/{DEFAULT_API_VERSION}/page-42"
        assert calls[0][1]["fields"] == "instagram_business_account"
        assert calls[0][1]["access_token"] == "EAAB_SECRET"

    def test_auto_resolution_in_preflight_create_publish_and_search_caches_once(self, monkeypatch):
        svc = InstagramService(user_id=None, access_token="tok", page_id="page-1")
        get_calls = []
        post_calls = []

        def fake_get(url, params=None, timeout=None):
            get_calls.append((url, params))
            if url.endswith("/page-1"):
                return FakeResponse(200, json_data={"instagram_business_account": {"id": "ig-777"}})
            if url.endswith("/ig-777"):
                return FakeResponse(200, json_data={"id": "ig-777", "username": "bot_acc"})
            if url.endswith("/ig_audio"):
                return FakeResponse(200, json_data={"data": [{"id": "aud-1", "title": "Track"}]})
            raise AssertionError(f"unexpected GET {url}")

        def fake_post(url, data=None, timeout=None):
            post_calls.append((url, data))
            if url.endswith("/ig-777/media"):
                return FakeResponse(200, json_data={"id": "cont-1"})
            if url.endswith("/ig-777/media_publish"):
                return FakeResponse(200, json_data={"id": "med-1"})
            raise AssertionError(f"unexpected POST {url}")

        monkeypatch.setattr("src.services.instagram.requests.get", fake_get)
        monkeypatch.setattr("src.services.instagram.requests.post", fake_post)

        info = svc.preflight_check()
        assert info["id"] == "ig-777"
        assert svc.user_id == "ig-777"

        cid = svc.create_container("https://example.com/v.mp4", "cap")
        assert cid == "cont-1"
        mid = svc.publish_container(cid)
        assert mid == "med-1"
        tracks = svc.search_audio("phonk")
        assert [t.audio_id for t in tracks] == ["aud-1"]

        # Page lookup happened only once across all four calls.
        page_lookups = [u for u, _ in get_calls if u.endswith("/page-1")]
        assert len(page_lookups) == 1

    def test_auto_resolution_direct_from_create_container_and_search_audio(self, monkeypatch):
        svc_create = InstagramService(user_id=None, access_token="tok", page_id="page-2")
        svc_search = InstagramService(user_id=None, access_token="tok", page_id="page-3")

        def fake_get(url, params=None, timeout=None):
            if url.endswith("/page-2"):
                return FakeResponse(200, json_data={"instagram_business_account": {"id": "ig-2"}})
            if url.endswith("/page-3"):
                return FakeResponse(200, json_data={"instagram_business_account": {"id": "ig-3"}})
            if url.endswith("/ig_audio"):
                assert params["user_id"] == "ig-3"
                return FakeResponse(200, json_data={"data": []})
            raise AssertionError(f"unexpected GET {url}")

        def fake_post(url, data=None, timeout=None):
            assert url == f"https://graph.facebook.com/{DEFAULT_API_VERSION}/ig-2/media"
            return FakeResponse(200, json_data={"id": "c-2"})

        monkeypatch.setattr("src.services.instagram.requests.get", fake_get)
        monkeypatch.setattr("src.services.instagram.requests.post", fake_post)

        assert svc_create.create_container("https://example.com/v.mp4", "cap") == "c-2"
        assert svc_create.user_id == "ig-2"
        assert svc_search.search_audio() == []
        assert svc_search.user_id == "ig-3"

    def test_missing_linked_instagram_business_account_raises_auth_error(self, monkeypatch):
        svc = InstagramService(user_id=None, access_token="tok", page_id="page-no-ig")

        def fake_get(url, params=None, timeout=None):
            return FakeResponse(200, json_data={"id": "page-no-ig"})

        monkeypatch.setattr("src.services.instagram.requests.get", fake_get)

        with pytest.raises(InstagramAuthError):
            svc.resolve_ig_user_id_from_page()

    def test_discover_via_me_accounts_single_page_succeeds(self, monkeypatch):
        svc = InstagramService(user_id=None, access_token="tok")

        def fake_get(url, params=None, timeout=None):
            assert url == f"https://graph.facebook.com/{DEFAULT_API_VERSION}/me/accounts"
            assert params["fields"] == "id,name,instagram_business_account"
            return FakeResponse(
                200,
                json_data={
                    "data": [
                        {"id": "page-unlinked", "name": "Unlinked Page"},
                        {
                            "id": "page-linked",
                            "name": "Bot Page",
                            "instagram_business_account": {"id": "ig-999"},
                        },
                    ]
                },
            )

        monkeypatch.setattr("src.services.instagram.requests.get", fake_get)

        resolved = svc.resolve_ig_user_id_from_page()
        assert resolved == "ig-999"
        assert svc.user_id == "ig-999"
        assert svc.page_id == "page-linked"

    def test_discover_via_me_accounts_zero_linked_pages_raises_auth_error(self, monkeypatch):
        svc = InstagramService(user_id=None, access_token="tok")

        def fake_get(url, params=None, timeout=None):
            return FakeResponse(200, json_data={"data": [{"id": "page-1", "name": "No IG"}]})

        monkeypatch.setattr("src.services.instagram.requests.get", fake_get)

        with pytest.raises(InstagramAuthError):
            svc.resolve_ig_user_id_from_page()

    def test_discover_via_me_accounts_multiple_linked_pages_raises_publish_error(self, monkeypatch):
        svc = InstagramService(user_id=None, access_token="tok")

        def fake_get(url, params=None, timeout=None):
            return FakeResponse(
                200,
                json_data={
                    "data": [
                        {"id": "p1", "name": "Page One", "instagram_business_account": {"id": "ig-1"}},
                        {"id": "p2", "name": "Page Two", "instagram_business_account": {"id": "ig-2"}},
                    ]
                },
            )

        monkeypatch.setattr("src.services.instagram.requests.get", fake_get)

        with pytest.raises(InstagramPublishError) as exc:
            svc.resolve_ig_user_id_from_page()
        assert not isinstance(exc.value, InstagramAuthError)
        assert "FB_PAGE_ID" in str(exc.value)
        assert "p1" in str(exc.value) and "p2" in str(exc.value)

    def test_resolve_auth_error_sanitizes_token(self, monkeypatch):
        svc = InstagramService(user_id=None, access_token="EAAB_TOP_SECRET", page_id="page-1")

        def fake_get(url, params=None, timeout=None):
            return FakeResponse(
                400,
                json_data={
                    "error": {
                        "type": "OAuthException",
                        "code": 190,
                        "message": "Invalid token access_token=EAAB_TOP_SECRET",
                    }
                },
            )

        monkeypatch.setattr("src.services.instagram.requests.get", fake_get)

        with pytest.raises(InstagramAuthError) as exc:
            svc.resolve_ig_user_id_from_page()
        assert "EAAB_TOP_SECRET" not in str(exc.value)
        assert "REDACTED" in str(exc.value)


class TestSearchAudio:
    def test_search_audio_with_query_limit_and_fields(self, monkeypatch):
        svc = InstagramService(user_id="178414001", access_token="tok-audio")
        captured = {}

        def fake_get(url, params=None, timeout=None):
            captured["url"] = url
            captured["params"] = params
            return FakeResponse(
                200,
                json_data={
                    "data": [
                        {
                            "id": "audio-101",
                            "title": "Drift Phonk",
                            "audio_type": "music",
                            "artist_name": "DJ Phonk",
                            "duration_in_ms": 15000,
                        },
                        {
                            "id": "audio-102",
                            "title": "Night Drive",
                            "audio_type": "music",
                            "display_artist": "Synth Artist",
                            "ig_username": "synth_creator",
                        },
                    ]
                },
            )

        monkeypatch.setattr("src.services.instagram.requests.get", fake_get)

        tracks = svc.search_audio("phonk", audio_type="music", limit=5, fields=["id", "title"])
        assert captured["url"] == f"https://graph.facebook.com/{DEFAULT_API_VERSION}/ig_audio"
        assert captured["params"] == {
            "audio_type": "music",
            "user_id": "178414001",
            "access_token": "tok-audio",
            "search_query": "phonk",
            "limit": 5,
            "fields": "id,title",
        }
        assert len(tracks) == 2
        assert tracks[0] == AudioTrack(
            audio_id="audio-101",
            title="Drift Phonk",
            audio_type="music",
            artist_name="DJ Phonk",
            ig_username=None,
            duration_in_ms=15000,
            raw={
                "id": "audio-101",
                "title": "Drift Phonk",
                "audio_type": "music",
                "artist_name": "DJ Phonk",
                "duration_in_ms": 15000,
            },
        )
        assert tracks[1].audio_id == "audio-102"
        assert tracks[1].artist_name == "Synth Artist"
        assert tracks[1].ig_username == "synth_creator"

    def test_search_audio_original_sound(self, monkeypatch):
        svc = InstagramService(user_id="123", access_token="tok")
        captured = {}

        def fake_get(url, params=None, timeout=None):
            captured["params"] = params
            return FakeResponse(
                200,
                json_data={"data": [{"id": "orig-1", "title": "Original Audio", "audio_type": "original_sound"}]},
            )

        monkeypatch.setattr("src.services.instagram.requests.get", fake_get)

        tracks = svc.search_audio("meme", audio_type="original_sound")
        assert captured["params"]["audio_type"] == "original_sound"
        assert captured["params"]["search_query"] == "meme"
        assert tracks[0].audio_id == "orig-1"

    @pytest.mark.parametrize("query", [None, "", "   "])
    def test_search_audio_omits_search_query_when_missing_or_blank_for_trending(self, monkeypatch, query):
        svc = InstagramService(user_id="123", access_token="tok")
        captured = {}

        def fake_get(url, params=None, timeout=None):
            captured["params"] = params
            return FakeResponse(200, json_data={"data": []})

        monkeypatch.setattr("src.services.instagram.requests.get", fake_get)

        tracks = svc.search_audio(query)
        assert tracks == []
        assert "search_query" not in captured["params"]
        assert captured["params"]["audio_type"] == "music"
        assert captured["params"]["user_id"] == "123"

    @pytest.mark.parametrize(
        "kwargs",
        [
            {"audio_type": "podcast"},
            {"audio_type": ""},
            {"query": 123},
            {"limit": 0},
            {"limit": -1},
            {"limit": True},
            {"limit": "5"},
            {"fields": []},
            {"fields": "id,title"},
            {"fields": ["id", "   "]},
            {"fields": [123]},
        ],
    )
    def test_search_audio_invalid_arguments_raise_value_error_before_http(self, monkeypatch, kwargs):
        svc = InstagramService(user_id="123", access_token="tok")

        def forbid_http(*args, **kwargs):
            raise AssertionError("must validate arguments before HTTP request")

        monkeypatch.setattr("src.services.instagram.requests.get", forbid_http)

        with pytest.raises(ValueError):
            svc.search_audio(**kwargs)

    def test_search_audio_auth_error_raises_instagram_auth_error_and_redacts_token(self, monkeypatch):
        svc = InstagramService(user_id="123", access_token="EAAB_AUDIO_SECRET")

        def fake_get(url, params=None, timeout=None):
            return FakeResponse(
                401,
                json_data={
                    "error": {
                        "type": "OAuthException",
                        "code": 190,
                        "message": "expired access_token=EAAB_AUDIO_SECRET",
                    }
                },
            )

        monkeypatch.setattr("src.services.instagram.requests.get", fake_get)

        with pytest.raises(InstagramAuthError) as exc:
            svc.search_audio("phonk")
        assert "EAAB_AUDIO_SECRET" not in str(exc.value)
        assert "REDACTED" in str(exc.value)

    def test_search_audio_http_500_network_error_and_malformed_json_raise_audio_error(self, monkeypatch):
        svc = InstagramService(user_id="123", access_token="EAAB_SECRET")

        monkeypatch.setattr(
            "src.services.instagram.requests.get",
            lambda url, params=None, timeout=None: FakeResponse(
                500, json_data={"error": {"message": "server error access_token=EAAB_SECRET"}}
            ),
        )
        with pytest.raises(InstagramAudioError) as exc_500:
            svc.search_audio("phonk")
        assert "EAAB_SECRET" not in str(exc_500.value)

        def raise_req_err(url, params=None, timeout=None):
            raise requests.RequestException("GET /ig_audio?access_token=EAAB_SECRET failed")

        monkeypatch.setattr("src.services.instagram.requests.get", raise_req_err)
        with pytest.raises(InstagramAudioError) as exc_net:
            svc.search_audio("phonk")
        assert "EAAB_SECRET" not in str(exc_net.value)

        monkeypatch.setattr(
            "src.services.instagram.requests.get",
            lambda url, params=None, timeout=None: FakeResponse(200, json_error=True),
        )
        with pytest.raises(InstagramAudioError):
            svc.search_audio("phonk")

        monkeypatch.setattr(
            "src.services.instagram.requests.get",
            lambda url, params=None, timeout=None: FakeResponse(200, json_data={"unexpected": True}),
        )
        with pytest.raises(InstagramAudioError):
            svc.search_audio("phonk")


class TestAudioConfigurationAndReelsPublish:
    def test_audio_configuration_defaults_and_boundaries(self):
        default_cfg = AudioConfiguration(audio_id=" 999 ")
        assert default_cfg.audio_id == "999"
        assert default_cfg.to_api_payload() == {
            "audio_id": "999",
            "audio_volume": 100,
            "video_volume": 100,
        }

        min_cfg = AudioConfiguration(audio_id="1", audio_volume=1, video_volume=1)
        assert min_cfg.to_api_payload() == {"audio_id": "1", "audio_volume": 1, "video_volume": 1}

        max_cfg = AudioConfiguration(audio_id="2", audio_volume=100, video_volume=100)
        assert max_cfg.to_api_payload() == {"audio_id": "2", "audio_volume": 100, "video_volume": 100}

    @pytest.mark.parametrize(
        "bad_input",
        [
            {"audio_id": ""},
            {"audio_id": "   "},
            {"audio_id": None},
            {"audio_id": 123},
            {"audio_volume": 50},
            {"audio_id": "999", "audio_volume": 0},
            {"audio_id": "999", "audio_volume": -5},
            {"audio_id": "999", "audio_volume": 101},
            {"audio_id": "999", "video_volume": 0},
            {"audio_id": "999", "video_volume": 101},
            {"audio_id": "999", "audio_volume": True},
            {"audio_id": "999", "video_volume": False},
            {"audio_id": "999", "audio_volume": 50.5},
            {"audio_id": "999", "video_volume": "50"},
            {"audio_id": "999", "audio_volume": None},
            {"audio_id": "999", "video_volume": None},
            {"audio_id": "999", "extra_key": 1},
            "not-a-mapping",
        ],
    )
    def test_create_container_invalid_audio_configuration_raises_value_error_before_http(self, monkeypatch, bad_input):
        svc = InstagramService(user_id="123", access_token="tok")

        def forbid_http(*args, **kwargs):
            raise AssertionError("must validate audio_configuration before any HTTP request")

        monkeypatch.setattr("src.services.instagram.requests.post", forbid_http)
        monkeypatch.setattr("src.services.instagram.requests.get", forbid_http)

        with pytest.raises(ValueError):
            svc.create_container(
                video_url="https://example.com/v.mp4",
                caption="hello",
                audio_configuration=bad_input,
            )

    def test_create_container_serializes_audio_configuration_and_omits_when_none(self, monkeypatch):
        svc = InstagramService(user_id="123", access_token="tok")
        posted = []

        def fake_post(url, data=None, timeout=None):
            posted.append((url, data))
            return FakeResponse(200, json_data={"id": f"container-{len(posted)}"})

        monkeypatch.setattr("src.services.instagram.requests.post", fake_post)

        # Dataclass input
        cid1 = svc.create_container(
            "https://example.com/v.mp4",
            "with dataclass",
            audio_configuration=AudioConfiguration(audio_id="999", audio_volume=80, video_volume=20),
        )
        assert cid1 == "container-1"
        assert posted[0][0] == f"https://graph.facebook.com/{DEFAULT_API_VERSION}/123/media"
        assert json.loads(posted[0][1]["audio_configuration"]) == {
            "audio_id": "999",
            "audio_volume": 80,
            "video_volume": 20,
        }

        # Mapping input with defaulted volumes
        cid2 = svc.create_container(
            "https://example.com/v.mp4",
            "with dict",
            audio_configuration={"audio_id": "888"},
        )
        assert cid2 == "container-2"
        assert json.loads(posted[1][1]["audio_configuration"]) == {
            "audio_id": "888",
            "audio_volume": 100,
            "video_volume": 100,
        }

        # None omits key
        cid3 = svc.create_container("https://example.com/v.mp4", "without audio")
        assert cid3 == "container-3"
        assert "audio_configuration" not in posted[2][1]

    def test_publish_reel_forwards_audio_configuration_through_full_flow(self, monkeypatch):
        svc = InstagramService(user_id="123", access_token="tok")
        captured = {}

        def fake_post(url, data=None, timeout=None):
            if url.endswith("/123/media"):
                captured["media_data"] = data
                return FakeResponse(200, json_data={"id": "cont-audio"})
            if url.endswith("/123/media_publish"):
                captured["publish_data"] = data
                return FakeResponse(200, json_data={"id": "media-audio"})
            raise AssertionError(f"unexpected POST {url}")

        def fake_get(url, params=None, timeout=None):
            assert url == f"https://graph.facebook.com/{DEFAULT_API_VERSION}/cont-audio"
            return FakeResponse(200, json_data={"status": "FINISHED", "status_code": "FINISHED"})

        monkeypatch.setattr("src.services.instagram.requests.post", fake_post)
        monkeypatch.setattr("src.services.instagram.requests.get", fake_get)
        monkeypatch.setattr("src.services.instagram.time.sleep", lambda _: None)

        res = svc.publish_reel(
            video_url="https://example.com/reel.mp4",
            caption="with music",
            poll_seconds=1,
            max_polls=2,
            audio_configuration={"audio_id": "track-42", "audio_volume": 75, "video_volume": 25},
        )
        assert res == PublishResult(media_id="media-audio", container_id="cont-audio")
        assert json.loads(captured["media_data"]["audio_configuration"]) == {
            "audio_id": "track-42",
            "audio_volume": 75,
            "video_volume": 25,
        }
        assert captured["publish_data"]["creation_id"] == "cont-audio"


class TestPreflightCheck:
    def test_preflight_success_returns_account_info(self, monkeypatch):
        svc = InstagramService(user_id="123", access_token="tok")

        def fake_get(url, params=None, timeout=None):
            assert "access_token" not in url  # never leaked into the URL path itself
            return FakeResponse(200, json_data={"id": "123", "username": "shitpostbot"})

        monkeypatch.setattr("src.services.instagram.requests.get", fake_get)

        result = svc.preflight_check()
        assert result["username"] == "shitpostbot"

    def test_preflight_auth_failure_raises_typed_auth_error(self, monkeypatch):
        svc = InstagramService(user_id="123", access_token="bad-token")

        def fake_get(url, params=None, timeout=None):
            return FakeResponse(400, json_data={"error": {"type": "OAuthException", "code": 190, "message": "bad token"}})

        monkeypatch.setattr("src.services.instagram.requests.get", fake_get)

        with pytest.raises(InstagramAuthError):
            svc.preflight_check()

    def test_preflight_missing_credentials_raises_auth_error_without_calling_api(self, monkeypatch):
        svc = InstagramService(user_id="", access_token="")

        def fake_get(*args, **kwargs):
            raise AssertionError("must not call the API with no credentials configured")

        monkeypatch.setattr("src.services.instagram.requests.get", fake_get)

        with pytest.raises(InstagramAuthError):
            svc.preflight_check()


class TestPublishReelDistinguishesFailureStages:
    def test_container_error_is_typed_and_never_silently_succeeds(self, monkeypatch):
        svc = InstagramService(user_id="123", access_token="tok")

        def fake_post(url, data=None, timeout=None):
            if "/media_publish" in url:
                raise AssertionError("must not reach media_publish if container creation failed")
            return FakeResponse(500, json_data={"error": {"message": "internal error"}})

        monkeypatch.setattr("src.services.instagram.requests.post", fake_post)

        with pytest.raises(InstagramContainerError):
            svc.create_container(video_url="https://example.com/video.mp4", caption="hello")

    def test_media_publish_error_is_typed(self, monkeypatch):
        svc = InstagramService(user_id="123", access_token="tok")

        def fake_post(url, data=None, timeout=None):
            return FakeResponse(500, json_data={"error": {"message": "publish failed"}})

        monkeypatch.setattr("src.services.instagram.requests.post", fake_post)

        with pytest.raises(InstagramMediaPublishError):
            svc.publish_container("container-123")

    def test_auth_error_detected_across_stages(self, monkeypatch):
        svc = InstagramService(user_id="123", access_token="expired-tok")

        def fake_post(url, data=None, timeout=None):
            return FakeResponse(401, json_data={"error": {"type": "OAuthException", "code": 190}})

        monkeypatch.setattr("src.services.instagram.requests.post", fake_post)

        with pytest.raises(InstagramAuthError):
            svc.create_container(video_url="https://example.com/video.mp4", caption="hello")


class TestGetVideoDuration:
    def test_uses_resolved_ffprobe_and_single_nokey_flag(self, monkeypatch):
        svc = InstagramService(user_id="123", access_token="tok")
        captured = {}

        def fake_resolve(name):
            captured["resolved_name"] = name
            return "/opt/homebrew/bin/ffprobe"

        def fake_run(cmd, capture_output=False, text=False, timeout=None):
            captured["cmd"] = cmd
            return subprocess.CompletedProcess(args=cmd, returncode=0, stdout="12.5\n", stderr="")

        monkeypatch.setattr("src.services.instagram.resolve_executable", fake_resolve)
        monkeypatch.setattr("src.services.instagram.subprocess.run", fake_run)

        duration = svc.get_video_duration(Path("data/output/sample.mp4"))

        assert duration == 12.5
        assert captured["resolved_name"] == "ffprobe"
        assert captured["cmd"][0] == "/opt/homebrew/bin/ffprobe"
        of_idx = captured["cmd"].index("-of")
        assert captured["cmd"][of_idx + 1] == "default=noprint_wrappers=1:nokey=1"
        assert ":nokey=1:nokey=1" not in " ".join(captured["cmd"])


class TestInstagramLoginHostAutodetect:
    def test_ig_token_on_facebook_host_switches_to_instagram_host(self):
        svc = InstagramService(user_id="1", access_token="IGAAexampletoken", graph_base_url="https://graph.facebook.com")
        assert svc.graph_base_url == "https://graph.instagram.com"
        assert svc.is_instagram_login

    def test_ig_token_with_default_host_switches(self):
        svc = InstagramService(user_id="1", access_token="IGAAexampletoken")
        assert svc.graph_base_url == "https://graph.instagram.com"

    def test_facebook_token_keeps_facebook_host(self):
        svc = InstagramService(user_id="1", access_token="EAAexampletoken")
        assert svc.graph_base_url == "https://graph.facebook.com"
        assert not svc.is_instagram_login

    def test_ig_token_keeps_custom_host(self):
        svc = InstagramService(user_id="1", access_token="IGAAexampletoken", graph_base_url="https://custom.graph.example.com")
        assert svc.graph_base_url == "https://custom.graph.example.com"
