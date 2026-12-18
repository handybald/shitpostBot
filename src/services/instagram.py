"""
Instagram Graph API service for uploading and publishing reels.

Handles:
- Page-linked Instagram Business/Creator user ID resolution (Facebook Login)
- Instagram Audio API search (/ig_audio) and Reels audio_configuration
- Media container creation
- Status polling
- Publishing to Instagram
- Metrics retrieval
- S3 integration for video hosting
- Read-only preflight credential/permission validation

Failures are always represented as typed exceptions (never silently
swallowed or converted into a fake success) so callers can persist durable,
distinguishable state.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
import json
from pathlib import Path
import subprocess
import time
from typing import Any, Dict, Optional, Union
from urllib.parse import urlparse

import boto3
from botocore.exceptions import BotoCoreError, ClientError
import requests

from src.utils.config_loader import get_config_instance
from src.utils.executables import resolve_executable
from src.utils.logger import get_logger

logger = get_logger(__name__)

# The Graph API version pinned here MUST be a currently-supported version.
# v19.0 expired on 2026-05-21 and must never be used as the active default;
# override via config/env if Meta deprecates this one too.
DEFAULT_API_VERSION = "v22.0"
FACEBOOK_GRAPH_BASE_URL = "https://graph.facebook.com"
INSTAGRAM_LOGIN_GRAPH_BASE_URL = "https://graph.instagram.com"
DEFAULT_GRAPH_BASE_URL = FACEBOOK_GRAPH_BASE_URL

VALID_AUDIO_TYPES = ("music", "original_sound")
MIN_AUDIO_VOLUME = 1
MAX_AUDIO_VOLUME = 100

_ACCESS_TOKEN_RE_PATTERNS = ("access_token",)


def sanitize_error_text(text: str) -> str:
    """Strip access tokens out of an error string before it is logged, sent
    to Telegram, or persisted to the database."""
    import re
    sanitized = text
    for key in _ACCESS_TOKEN_RE_PATTERNS:
        sanitized = re.sub(rf'{key}=[^&\s"\']+', f'{key}=***REDACTED***', sanitized)
        # JSON-ish "key": "value" or Python-repr-ish 'key': 'value'
        sanitized = re.sub(rf'([\'"]){key}\1\s*:\s*([\'"])[^\'"]*\2', rf'\1{key}\1: \g<2>***REDACTED***\2', sanitized)
    return sanitized


def _normalize_id(value: Any) -> str:
    """Normalize an ID that config_loader may have coerced to int (or None)."""
    if value is None or isinstance(value, bool):
        return ""
    return str(value).strip()


def _extract_error_data(response: Any) -> Any:
    """Extract JSON error body when available, falling back to response text."""
    if response.headers.get("content-type", "").startswith("application/json"):
        try:
            return response.json()
        except ValueError:
            return response.text
    return response.text


class InstagramPublishError(Exception):
    """Base class for all Instagram publishing failures. Always carries a
    sanitized (token-free) message safe to log/persist/send to Telegram."""

    def __init__(self, message: str):
        super().__init__(sanitize_error_text(message))


class InstagramAuthError(InstagramPublishError):
    """Authentication/authorization failure (bad/expired token, missing
    permissions, invalid app config)."""


class InstagramContainerError(InstagramPublishError):
    """Media container creation failed (bad video URL, invalid caption, etc.)."""


class InstagramProcessingTimeoutError(InstagramPublishError):
    """Container never reached FINISHED within the polling budget."""


class InstagramMediaPublishError(InstagramPublishError):
    """The media_publish call itself failed after a successfully processed container."""


class InstagramAudioError(InstagramPublishError):
    """Failures querying the Instagram Audio API (/ig_audio) or parsing its response."""


class InstagramUnsupportedFeatureError(InstagramPublishError):
    """Raised when a Facebook-Login-only feature is invoked against graph.instagram.com."""


@dataclass(frozen=True)
class PublishResult:
    """Structured success result for `publish_reel`. There is no "silent
    failure" representation - failures are always raised exceptions."""
    media_id: str
    container_id: str


@dataclass(frozen=True)
class AudioConfiguration:
    """Validated audio_configuration payload for Reels container creation."""

    audio_id: str
    audio_volume: int = 100
    video_volume: int = 100

    def __post_init__(self) -> None:
        if not isinstance(self.audio_id, str) or not self.audio_id.strip():
            raise ValueError("audio_id must be a non-empty string")
        object.__setattr__(self, "audio_id", self.audio_id.strip())

        for field_name, value in (
            ("audio_volume", self.audio_volume),
            ("video_volume", self.video_volume),
        ):
            if isinstance(value, bool) or not isinstance(value, int):
                raise ValueError(
                    f"{field_name} must be an integer between {MIN_AUDIO_VOLUME} and {MAX_AUDIO_VOLUME}"
                )
            if not (MIN_AUDIO_VOLUME <= value <= MAX_AUDIO_VOLUME):
                raise ValueError(
                    f"{field_name} must be between {MIN_AUDIO_VOLUME} and {MAX_AUDIO_VOLUME}, got {value}"
                )

    def to_api_payload(self) -> Dict[str, Any]:
        """Return the dict shape expected by Meta's audio_configuration parameter."""
        return {
            "audio_id": self.audio_id,
            "audio_volume": self.audio_volume,
            "video_volume": self.video_volume,
        }

    @classmethod
    def from_mapping(cls, data: Mapping[str, Any]) -> "AudioConfiguration":
        """Validate and construct an AudioConfiguration from a mapping."""
        if not isinstance(data, Mapping):
            raise ValueError("audio_configuration must be an AudioConfiguration or mapping")
        allowed_keys = {"audio_id", "audio_volume", "video_volume"}
        unknown_keys = set(data.keys()) - allowed_keys
        if unknown_keys:
            unknown_list = ", ".join(sorted(str(k) for k in unknown_keys))
            raise ValueError(f"Unknown audio_configuration key(s): {unknown_list}")
        if "audio_id" not in data:
            raise ValueError("audio_configuration requires 'audio_id'")
        return cls(
            audio_id=data["audio_id"],
            audio_volume=data["audio_volume"] if "audio_volume" in data else 100,
            video_volume=data["video_volume"] if "video_volume" in data else 100,
        )


@dataclass(frozen=True)
class AudioTrack:
    """Normalized track metadata returned by GET /ig_audio."""

    audio_id: str
    title: Optional[str] = None
    audio_type: Optional[str] = None
    artist_name: Optional[str] = None
    ig_username: Optional[str] = None
    duration_in_ms: Optional[int] = None
    raw: Dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_api_dict(cls, item: Mapping[str, Any]) -> "AudioTrack":
        """Parse a single /ig_audio item into an AudioTrack."""
        if not isinstance(item, Mapping):
            raise InstagramAudioError(
                f"Invalid audio track entry in /ig_audio response: expected mapping, got {type(item).__name__}"
            )
        raw_id = item.get("id") if item.get("id") is not None else item.get("audio_id")
        audio_id = _normalize_id(raw_id)
        if not audio_id:
            raise InstagramAudioError(f"Audio track entry missing non-empty 'id': {item}")
        return cls(
            audio_id=audio_id,
            title=item.get("title"),
            audio_type=item.get("audio_type"),
            artist_name=item.get("artist_name") or item.get("display_artist"),
            ig_username=item.get("ig_username"),
            duration_in_ms=item.get("duration_in_ms"),
            raw=dict(item),
        )


def _is_auth_error(error_data: Any) -> bool:
    """Best-effort detection of Graph API auth/permission failures from an
    error response body, regardless of exact shape."""
    try:
        if isinstance(error_data, dict):
            err = error_data.get("error", error_data)
            err_type = str(err.get("type", "")).lower()
            err_code = err.get("code")
            err_subcode = err.get("error_subcode")
            if "oauth" in err_type or err_code in (190, 200, 10) or err_subcode in (458, 459, 460, 463, 467):
                return True
    except Exception:
        pass
    return False


class InstagramService:
    """Wrapper around Instagram Graph API for reel uploading and publishing."""

    def __init__(
        self,
        user_id: Optional[str] = None,
        access_token: Optional[str] = None,
        api_version: str = DEFAULT_API_VERSION,
        graph_base_url: str = DEFAULT_GRAPH_BASE_URL,
        page_id: Optional[str] = None,
    ):
        """
        Initialize Instagram service.

        Args:
            user_id: Instagram Business/Creator Account ID (optional if page_id
                is provided for Facebook Login resolution)
            access_token: Instagram/Facebook Graph API access token
            api_version: API version (configurable - default is NOT the
                expired v19.0)
            graph_base_url: Graph API host, defaulting to graph.facebook.com
                (Instagram API with Facebook Login). graph.instagram.com
                (Instagram Login) can be selected for plain publishing without
                Page resolution or Instagram Audio API support.
            page_id: Optional Facebook Page ID used to resolve the linked
                Instagram Business/Creator account ID on graph.facebook.com
        """
        self.user_id = _normalize_id(user_id)
        self.page_id = _normalize_id(page_id) or None
        self.access_token = (
            (access_token or "").strip()
            if isinstance(access_token, str)
            else (str(access_token).strip() if access_token is not None else "")
        )
        self.api_version = api_version
        self.graph_base_url = (graph_base_url or DEFAULT_GRAPH_BASE_URL).strip().rstrip("/")
        # Instagram Login user tokens ("IG…") are only accepted by graph.instagram.com;
        # graph.facebook.com rejects them ("Cannot parse access token"). Pick the
        # matching host automatically so no extra INSTAGRAM_GRAPH_BASE_URL is needed.
        if (
            self.access_token.startswith("IG")
            and urlparse(self.graph_base_url).hostname == urlparse(FACEBOOK_GRAPH_BASE_URL).hostname
        ):
            self.graph_base_url = INSTAGRAM_LOGIN_GRAPH_BASE_URL
        self.base_url = f"{self.graph_base_url}/{api_version}"

    @classmethod
    def from_config(cls):
        """Create service from configuration."""
        config = get_config_instance()
        return cls(
            user_id=config.get("instagram.user_id"),
            access_token=config.get("instagram.access_token"),
            api_version=config.get("instagram.api_version", DEFAULT_API_VERSION) or DEFAULT_API_VERSION,
            graph_base_url=config.get("instagram.graph_base_url", DEFAULT_GRAPH_BASE_URL) or DEFAULT_GRAPH_BASE_URL,
            page_id=config.get("instagram.page_id"),
        )

    @property
    def is_instagram_login(self) -> bool:
        """Return True when configured against the legacy Instagram Login host."""
        host = urlparse(self.graph_base_url).hostname
        return bool(host and host.lower() == "graph.instagram.com")

    def _require_facebook_login(self, feature: str) -> None:
        """Fail fast when a Facebook-Login-only feature is called on graph.instagram.com."""
        if self.is_instagram_login:
            raise InstagramUnsupportedFeatureError(
                f"{feature} is not supported with Instagram Login ({INSTAGRAM_LOGIN_GRAPH_BASE_URL}). "
                f"Configure INSTAGRAM_GRAPH_BASE_URL={FACEBOOK_GRAPH_BASE_URL} with Facebook Login credentials."
            )

    def resolve_ig_user_id_from_page(self, page_id: Optional[str] = None) -> str:
        """Resolve and cache the Instagram Business/Creator user ID linked to a Facebook Page.

        When ``page_id`` (or ``self.page_id``) is provided, queries
        ``GET /{page_id}?fields=instagram_business_account``. Otherwise queries
        ``GET /me/accounts?fields=id,name,instagram_business_account`` and requires
        exactly one linked Page.

        Raises:
            InstagramUnsupportedFeatureError: if configured for graph.instagram.com.
            InstagramAuthError: if access_token is missing, auth fails, or no linked IG account exists.
            InstagramPublishError: on network/API failures or ambiguous multiple linked Pages.
        """
        self._require_facebook_login("Page-linked Instagram user ID resolution")

        if not self.access_token:
            raise InstagramAuthError("Instagram access_token not configured")

        target_page_id = _normalize_id(page_id) or self.page_id

        if target_page_id:
            url = f"{self.base_url}/{target_page_id}"
            params = {
                "fields": "instagram_business_account",
                "access_token": self.access_token,
            }
            try:
                r = requests.get(url, params=params, timeout=30)
            except requests.RequestException as e:
                raise InstagramPublishError(f"Page IG user resolution request error: {e}")

            if not r.ok:
                error_data = _extract_error_data(r)
                if r.status_code == 401 or _is_auth_error(error_data):
                    raise InstagramAuthError(
                        f"Page IG user resolution auth failure ({r.status_code}): {error_data}"
                    )
                raise InstagramPublishError(
                    f"Page IG user resolution failed ({r.status_code}): {error_data}"
                )

            try:
                payload = r.json()
            except ValueError as e:
                raise InstagramPublishError(f"Invalid JSON in Page lookup response: {e}")

            if not isinstance(payload, dict):
                raise InstagramPublishError(f"Unexpected Page lookup response: {payload}")

            ig_acct = payload.get("instagram_business_account")
            if isinstance(ig_acct, dict):
                resolved_id = _normalize_id(ig_acct.get("id"))
                if resolved_id:
                    self.user_id = resolved_id
                    logger.info(f"Resolved Instagram user ID from Facebook Page {target_page_id}")
                    return resolved_id

            raise InstagramAuthError(
                f"Facebook Page '{target_page_id}' has no linked instagram_business_account; "
                "ensure an Instagram Business or Creator account is linked to this Page."
            )

        url = f"{self.base_url}/me/accounts"
        params = {
            "fields": "id,name,instagram_business_account",
            "access_token": self.access_token,
        }
        try:
            r = requests.get(url, params=params, timeout=30)
        except requests.RequestException as e:
            raise InstagramPublishError(f"Pages discovery request error: {e}")

        if not r.ok:
            error_data = _extract_error_data(r)
            if r.status_code == 401 or _is_auth_error(error_data):
                raise InstagramAuthError(
                    f"Pages discovery auth failure ({r.status_code}): {error_data}"
                )
            raise InstagramPublishError(
                f"Pages discovery failed ({r.status_code}): {error_data}"
            )

        try:
            payload = r.json()
        except ValueError as e:
            raise InstagramPublishError(f"Invalid JSON in /me/accounts response: {e}")

        if not isinstance(payload, dict) or not isinstance(payload.get("data"), list):
            raise InstagramPublishError(f"Unexpected /me/accounts response: {payload}")

        linked_pages = []
        for page in payload["data"]:
            if not isinstance(page, dict):
                continue
            ig_acct = page.get("instagram_business_account")
            if isinstance(ig_acct, dict):
                ig_id = _normalize_id(ig_acct.get("id"))
                if ig_id:
                    linked_pages.append((page, ig_id))

        if not linked_pages:
            raise InstagramAuthError(
                "No Facebook Page with a linked Instagram Business/Creator account found via /me/accounts; "
                "ensure a Business/Creator account is linked to a Page and the token grants pages_show_list."
            )

        if len(linked_pages) > 1:
            choices = ", ".join(
                f"{_normalize_id(p.get('id')) or '?'} ({p.get('name') or 'unnamed'})"
                for p, _ in linked_pages
            )
            raise InstagramPublishError(
                f"Multiple Facebook Pages with linked Instagram accounts found ({choices}); "
                "set FB_PAGE_ID or IG_USER_ID explicitly."
            )

        page, resolved_id = linked_pages[0]
        self.user_id = resolved_id
        discovered_page_id = _normalize_id(page.get("id"))
        if discovered_page_id:
            self.page_id = discovered_page_id
        logger.info("Resolved Instagram user ID from /me/accounts")
        return resolved_id

    def _ensure_user_id(self) -> str:
        """Return configured user_id, resolving via page_id if needed."""
        if not self.access_token:
            raise InstagramAuthError("Instagram user_id/access_token not configured")
        if self.user_id:
            return self.user_id
        if self.page_id:
            return self.resolve_ig_user_id_from_page(self.page_id)
        raise InstagramAuthError(
            "Instagram user_id (or page_id for Facebook Login resolution) not configured"
        )

    def search_audio(
        self,
        query: Optional[str] = None,
        *,
        audio_type: str = "music",
        limit: Optional[int] = None,
        fields: Optional[Sequence[str]] = None,
    ) -> list[AudioTrack]:
        """Search the Instagram Audio API (GET /ig_audio) for Sound Collection
        music or original sounds. Omit ``query`` (or pass blank) to fetch trending audio.

        Raises:
            InstagramUnsupportedFeatureError: if configured for graph.instagram.com.
            ValueError: if arguments are invalid (validated before any HTTP call).
            InstagramAuthError: on missing credentials or auth/permission failure.
            InstagramAudioError: on other API, network, or payload errors.
        """
        self._require_facebook_login("Instagram Audio API (/ig_audio)")

        if not isinstance(audio_type, str) or audio_type not in VALID_AUDIO_TYPES:
            raise ValueError(
                f"audio_type must be one of {VALID_AUDIO_TYPES}, got {audio_type!r}"
            )
        if query is not None and not isinstance(query, str):
            raise ValueError("query must be a string or None")
        if limit is not None and (isinstance(limit, bool) or not isinstance(limit, int) or limit < 1):
            raise ValueError("limit must be a positive integer")

        normalized_fields: Optional[list[str]] = None
        if fields is not None:
            if isinstance(fields, (str, bytes)) or not isinstance(fields, Sequence) or len(fields) == 0:
                raise ValueError("fields must be a non-empty sequence of non-blank strings")
            normalized_fields = []
            for entry in fields:
                if not isinstance(entry, str) or not entry.strip():
                    raise ValueError("fields must contain only non-blank strings")
                normalized_fields.append(entry.strip())

        user_id = self._ensure_user_id()

        url = f"{self.base_url}/ig_audio"
        params: Dict[str, Any] = {
            "audio_type": audio_type,
            "user_id": user_id,
            "access_token": self.access_token,
        }
        if query is not None and query.strip():
            params["search_query"] = query.strip()
        if limit is not None:
            params["limit"] = limit
        if normalized_fields:
            params["fields"] = ",".join(normalized_fields)

        try:
            r = requests.get(url, params=params, timeout=30)
        except requests.RequestException as e:
            raise InstagramAudioError(f"Request error during audio search: {e}")

        if not r.ok:
            error_data = _extract_error_data(r)
            if r.status_code == 401 or _is_auth_error(error_data):
                raise InstagramAuthError(
                    f"Audio search auth failure ({r.status_code}): {error_data}"
                )
            raise InstagramAudioError(
                f"Audio search failed ({r.status_code}): {error_data}"
            )

        try:
            payload = r.json()
        except ValueError as e:
            raise InstagramAudioError(f"Invalid JSON in audio search response: {e}")

        if not isinstance(payload, dict) or not isinstance(payload.get("data"), list):
            raise InstagramAudioError(f"Unexpected audio search response shape: {payload}")

        return [AudioTrack.from_api_dict(item) for item in payload["data"]]

    def get_video_duration(self, video_path: Path) -> float:
        """Extract video duration using ffprobe."""
        try:
            cmd = [
                resolve_executable("ffprobe"), "-v", "error", "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1",
                video_path.as_posix()
            ]
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
            return float(result.stdout.strip())
        except Exception as e:
            logger.warning(f"Could not get video duration: {e}")
            return 0.0

    def s3_upload_and_presign(
        self,
        local_path: Path,
        bucket: str,
        region: str = "us-east-1",
        s3_key: Optional[str] = None,
        expires: int = 3600
    ) -> str:
        """
        Upload video to S3 and return presigned URL.

        Args:
            local_path: Path to local video file
            bucket: S3 bucket name
            region: AWS region
            s3_key: Custom S3 key (default: reels/{filename})
            expires: URL expiration in seconds

        Returns:
            Presigned S3 URL
        """
        s3 = boto3.client("s3", region_name=region)

        # Use custom key or default to reels/ directory
        if s3_key is None:
            s3_key = f"reels/{local_path.name}"

        logger.info(f"Uploading {local_path.name} to S3 bucket {bucket} as {s3_key}")

        try:
            s3.upload_file(
                local_path.as_posix(),
                bucket,
                s3_key,
                ExtraArgs={"ContentType": "video/mp4"}
            )
            logger.info(f"S3 upload complete: {s3_key}")
        except (BotoCoreError, ClientError) as e:
            logger.error(f"S3 upload failed: {e}")
            raise

        url = s3.generate_presigned_url(
            ClientMethod="get_object",
            Params={"Bucket": bucket, "Key": s3_key},
            ExpiresIn=expires,
        )
        return url

    def preflight_check(self) -> Dict[str, Any]:
        """Read-only validation that credentials and permissions are usable,
        WITHOUT creating any media or publishing anything.

        Returns:
            Dict with account info (id, username if available) on success.

        Raises:
            InstagramAuthError: if credentials/permissions are invalid.
            InstagramPublishError: for any other failure reaching the API.
        """
        user_id = self._ensure_user_id()

        url = f"{self.base_url}/{user_id}"
        params = {"fields": "id,username", "access_token": self.access_token}

        try:
            r = requests.get(url, params=params, timeout=30)
        except requests.RequestException as e:
            raise InstagramPublishError(f"Preflight request error: {e}")

        if not r.ok:
            error_data = _extract_error_data(r)
            if r.status_code == 401 or _is_auth_error(error_data):
                raise InstagramAuthError(f"Preflight auth check failed ({r.status_code}): {error_data}")
            raise InstagramPublishError(f"Preflight check failed ({r.status_code}): {error_data}")

        logger.info("Instagram preflight check passed")
        return r.json()

    def create_container(
        self,
        video_url: str,
        caption: str,
        video_path: Optional[Path] = None,
        audio_configuration: Optional[Union[AudioConfiguration, Mapping[str, Any]]] = None,
    ) -> str:
        """
        Create a media container on Instagram.

        Args:
            video_url: URL to the video (S3 or other)
            caption: Post caption
            video_path: Optional local path to extract duration
            audio_configuration: Optional AudioConfiguration or mapping
                (audio_id, audio_volume 1-100, video_volume 1-100); requires
                Facebook Login (graph.facebook.com).

        Returns:
            Container ID for polling

        Raises:
            InstagramUnsupportedFeatureError: if audio_configuration is passed on graph.instagram.com.
            ValueError: if audio_configuration is invalid.
            InstagramAuthError: if the failure is an auth/permission failure.
            InstagramContainerError: for any other container-creation failure.
        """
        audio_cfg: Optional[AudioConfiguration] = None
        if audio_configuration is not None:
            self._require_facebook_login("Reels audio_configuration")
            if isinstance(audio_configuration, AudioConfiguration):
                audio_cfg = audio_configuration
            elif isinstance(audio_configuration, Mapping):
                audio_cfg = AudioConfiguration.from_mapping(audio_configuration)
            else:
                raise ValueError("audio_configuration must be an AudioConfiguration or mapping")

        user_id = self._ensure_user_id()
        url = f"{self.base_url}/{user_id}/media"

        data: Dict[str, Any] = {
            "media_type": "REELS",
            "video_url": video_url,
            "caption": caption,
            "access_token": self.access_token,
        }

        if audio_cfg is not None:
            data["audio_configuration"] = json.dumps(audio_cfg.to_api_payload())

        # Add video duration if available
        if video_path:
            duration = self.get_video_duration(video_path)
            if duration > 0:
                data["video_duration"] = int(duration)

        logger.info("Creating media container...")

        try:
            r = requests.post(url, data=data, timeout=120)
        except requests.RequestException as e:
            raise InstagramContainerError(f"Request error during container creation: {e}")

        if not r.ok:
            error_data = _extract_error_data(r)
            logger.error(f"Container creation failed: {sanitize_error_text(str(error_data))}")
            if r.status_code == 401 or _is_auth_error(error_data):
                raise InstagramAuthError(f"Container creation auth failure ({r.status_code}): {error_data}")
            raise InstagramContainerError(f"Container creation failed ({r.status_code}): {error_data}")

        response = r.json()
        if "id" not in response:
            raise InstagramContainerError(f"No container ID in response: {response}")

        logger.info(f"Container created: {response['id']}")
        return response["id"]

    def get_status(self, creation_id: str) -> Dict[str, Any]:
        """
        Poll the status of a media container.

        Args:
            creation_id: Container ID returned from create_container()

        Returns:
            Status response dict with 'status' and 'status_code'

        Raises:
            InstagramAuthError: if the failure is an auth/permission failure.
            InstagramContainerError: for any other status-check failure.
        """
        url = f"{self.base_url}/{creation_id}"

        params = {
            "fields": "status,status_code",
            "access_token": self.access_token
        }

        try:
            r = requests.get(url, params=params, timeout=30)
        except requests.RequestException as e:
            raise InstagramContainerError(f"Request error during status check: {e}")

        if not r.ok:
            error_data = _extract_error_data(r)
            logger.error(f"Status check failed: {sanitize_error_text(str(error_data))}")
            if r.status_code == 401 or _is_auth_error(error_data):
                raise InstagramAuthError(f"Status check auth failure ({r.status_code}): {error_data}")
            raise InstagramContainerError(f"Status check failed ({r.status_code}): {error_data}")

        return r.json()

    def publish_container(self, creation_id: str) -> str:
        """
        Publish a finished media container to Instagram.

        Args:
            creation_id: Container ID (must have status=FINISHED)

        Returns:
            Published media ID

        Raises:
            InstagramAuthError: if the failure is an auth/permission failure.
            InstagramMediaPublishError: for any other media_publish failure.
        """
        user_id = self._ensure_user_id()
        url = f"{self.base_url}/{user_id}/media_publish"

        data = {
            "creation_id": creation_id,
            "access_token": self.access_token
        }

        logger.info("Publishing media...")

        try:
            r = requests.post(url, data=data, timeout=60)
        except requests.RequestException as e:
            raise InstagramMediaPublishError(f"Request error during publish: {e}")

        if not r.ok:
            error_data = _extract_error_data(r)
            logger.error(f"Publish failed: {sanitize_error_text(str(error_data))}")
            if r.status_code == 401 or _is_auth_error(error_data):
                raise InstagramAuthError(f"Publish auth failure ({r.status_code}): {error_data}")
            raise InstagramMediaPublishError(f"Publish failed ({r.status_code}): {error_data}")

        response = r.json()
        if "id" not in response:
            raise InstagramMediaPublishError(f"No media ID in publish response: {response}")

        logger.info(f"Published successfully: {response['id']}")
        return response["id"]

    def publish_reel(
        self,
        video_url: str,
        caption: str,
        video_path: Optional[Path] = None,
        poll_seconds: int = 5,
        max_polls: int = 60,
        audio_configuration: Optional[Union[AudioConfiguration, Mapping[str, Any]]] = None,
    ) -> PublishResult:
        """
        Full workflow: create container -> poll -> publish.

        Args:
            video_url: URL to video
            caption: Post caption
            video_path: Optional local path for duration extraction
            poll_seconds: Poll interval
            max_polls: Maximum poll attempts
            audio_configuration: Optional AudioConfiguration or mapping for
                attaching Instagram Audio API music/sound to the Reel.

        Returns:
            PublishResult on success.

        Raises:
            InstagramUnsupportedFeatureError, ValueError,
            InstagramAuthError, InstagramContainerError,
            InstagramProcessingTimeoutError, InstagramMediaPublishError:
            distinguishing exactly which stage failed. Never returns a fake
            success - a failure always raises.
        """
        creation_id = self.create_container(
            video_url,
            caption,
            video_path,
            audio_configuration=audio_configuration,
        )

        logger.info(f"Polling status (max {max_polls} attempts, {poll_seconds}s interval)...")

        finished = False
        for attempt in range(max_polls):
            time.sleep(poll_seconds)

            status_data = self.get_status(creation_id)
            status = status_data.get("status")

            logger.info(f"[{attempt + 1}/{max_polls}] status: {status}")

            if status == "FINISHED":
                logger.info("Container finished, proceeding to publish")
                finished = True
                break
            elif status in ("ERROR", "FAILED"):
                raise InstagramContainerError(f"Processing failed: {status_data}")

        if not finished:
            raise InstagramProcessingTimeoutError(
                f"Container did not finish within {max_polls} polls ({max_polls * poll_seconds}s)"
            )

        media_id = self.publish_container(creation_id)
        return PublishResult(media_id=media_id, container_id=creation_id)

    def get_metrics(self, media_id: str, fields: Optional[list] = None) -> Dict[str, Any]:
        """
        Get metrics for a published post.

        Args:
            media_id: Instagram media ID
            fields: Metrics to retrieve (default: likes, comments, shares)

        Returns:
            Metrics dict

        Raises:
            Exception: If retrieval fails
        """
        if fields is None:
            fields = ["like_count", "comments_count", "ig_media_product_type"]

        url = f"{self.base_url}/{media_id}"

        params = {
            "fields": ",".join(fields),
            "access_token": self.access_token
        }

        try:
            r = requests.get(url, params=params, timeout=30)

            if not r.ok:
                error_data = _extract_error_data(r)
                logger.error(f"Metrics retrieval failed: {sanitize_error_text(str(error_data))}")
                raise Exception(sanitize_error_text(f"Metrics retrieval failed ({r.status_code}): {error_data}"))

            return r.json()

        except requests.RequestException as e:
            logger.error(f"Request error during metrics retrieval: {sanitize_error_text(str(e))}")
            raise
