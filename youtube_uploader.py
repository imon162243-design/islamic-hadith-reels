#!/usr/bin/env python3
"""
Official YouTube Data API v3 Resumable Shorts & Custom Thumbnail Uploader.
Uploads vertical 9:16 MP4 Shorts directly via YouTube's resumable upload endpoint,
waits for server-side video processing to complete (required for Shorts custom thumbnails
per late-2026 YouTube Data API v3 specs), and sets the custom 1080x1920 JPEG thumbnail.

Zero third-party dependencies (pure Python 3 stdlib).

Required environment variables (saved in GitHub Secrets):
  YOUTUBE_CLIENT_ID       - Google Cloud OAuth 2.0 Client ID
  YOUTUBE_CLIENT_SECRET   - Google Cloud OAuth 2.0 Client Secret
  YOUTUBE_REFRESH_TOKEN   - OAuth 2.0 Refresh Token (scopes: youtube.upload + youtube.force-ssl)

Optional environment variables:
  YOUTUBE_PRIVACY_STATUS  - public (default), unlisted, or private
"""

import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

OAUTH_TOKEN_URL = "https://oauth2.googleapis.com/token"
YOUTUBE_UPLOAD_VIDEO_URL = "https://www.googleapis.com/upload/youtube/v3/videos"
YOUTUBE_VIDEOS_URL = "https://www.googleapis.com/youtube/v3/videos"
YOUTUBE_UPLOAD_THUMBNAIL_URL = "https://www.googleapis.com/upload/youtube/v3/thumbnails/set"


class YouTubeAPIError(RuntimeError):
    def __init__(self, message: str, status_code: int | None = None):
        super().__init__(message)
        self.status_code = status_code


def youtube_credentials_configured() -> bool:
    """Return True when all three YouTube OAuth 2.0 environment variables are set."""
    return bool(
        os.environ.get("YOUTUBE_CLIENT_ID", "").strip()
        and os.environ.get("YOUTUBE_CLIENT_SECRET", "").strip()
        and os.environ.get("YOUTUBE_REFRESH_TOKEN", "").strip()
    )


def sanitize_title(title: str, ensure_shorts_tag: bool = True, max_chars: int = 100) -> str:
    """Clean title to satisfy YouTube Data API rules (<=100 chars, no < or >, single line)."""
    cleaned = re.sub(r"[<>]", "", title or "")
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if not cleaned:
        cleaned = "Islamic Reminder"

    suffix = " #Shorts"
    has_shorts = bool(re.search(r"(?i)#shorts\b", cleaned))
    if ensure_shorts_tag and not has_shorts:
        budget = max_chars - len(suffix)
        if len(cleaned) > budget:
            trimmed = cleaned[: max(1, budget - 1)].rstrip()
            if " " in trimmed and len(trimmed) > 15:
                trimmed = trimmed.rsplit(" ", 1)[0].rstrip(" |,-–—:")
            cleaned = f"{trimmed}…"
        cleaned = f"{cleaned}{suffix}"
    elif len(cleaned) > max_chars:
        trimmed = cleaned[: max_chars - 1].rstrip()
        if " " in trimmed and len(trimmed) > 15:
            trimmed = trimmed.rsplit(" ", 1)[0].rstrip(" |,-–—:")
        cleaned = f"{trimmed}…"

    return cleaned[:max_chars]


def sanitize_description(description: str, max_utf8_bytes: int = 4800) -> str:
    """Clean description to satisfy YouTube Data API rules (no < or >, <= 5000 UTF-8 bytes)."""
    cleaned = re.sub(r"[<>]", "", description or "").strip()
    if "#Shorts" not in cleaned and "#shorts" not in cleaned:
        cleaned = f"{cleaned}\n\n#Shorts" if cleaned else "#Shorts"

    encoded = cleaned.encode("utf-8")
    if len(encoded) <= max_utf8_bytes:
        return cleaned

    # Trim safely on UTF-8 boundary and line/word boundary
    truncated = encoded[: max_utf8_bytes - 4].decode("utf-8", errors="ignore").rstrip()
    if "\n" in truncated:
        last_nl = truncated.rfind("\n")
        if last_nl > len(truncated) // 2:
            truncated = truncated[:last_nl].rstrip()
    return f"{truncated}…"


def sanitize_tags(tags: list[str] | None, max_total_chars: int = 450) -> list[str]:
    """Normalize tags (no #, <, >, duplicates) within YouTube's 500-char combined limit."""
    if not tags:
        return []
    result: list[str] = []
    seen: set[str] = set()
    total = 0
    for raw in tags:
        tag = re.sub(r"[#<>,]", "", str(raw or "")).strip()
        tag = re.sub(r"\s+", " ", tag)
        if not tag or len(tag) > 60:
            continue
        key = tag.casefold()
        if key in seen:
            continue
        # YouTube counts quotes around multi-word tags plus comma separators
        cost = len(tag) + (2 if " " in tag else 0) + (1 if result else 0)
        if total + cost > max_total_chars:
            break
        seen.add(key)
        result.append(tag)
        total += cost
    return result


def _http_request(
    url: str,
    method: str = "GET",
    data: bytes | None = None,
    headers: dict[str, str] | None = None,
    timeout: int = 120,
    retries: int = 3,
    safe_label: str = "",
) -> tuple[int, dict[str, str], bytes]:
    """Perform an HTTP request with retries on transient 5xx/network errors (never logs secrets)."""
    label = safe_label or f"{method} {urllib.parse.urlsplit(url).path}"
    last_err: Exception | None = None
    for attempt in range(1, retries + 1):
        req = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                resp_headers = {k.lower(): v for k, v in resp.headers.items()}
                return resp.status, resp_headers, resp.read()
        except urllib.error.HTTPError as e:
            err_body = e.read().decode("utf-8", errors="replace")
            # Truncate huge HTML error pages while keeping JSON error details intact
            snippet = err_body[:800]
            last_err = YouTubeAPIError(f"HTTP {e.code} on {label}: {snippet}", status_code=e.code)
            if e.code in {429, 500, 502, 503, 504} and attempt < retries:
                wait_s = attempt * 6
                print(f"  [YouTube] Transient HTTP {e.code} on {label} (attempt {attempt}/{retries}); retrying in {wait_s}s...")
                time.sleep(wait_s)
                continue
            raise last_err from e
        except urllib.error.URLError as e:
            last_err = YouTubeAPIError(f"Network error on {label}: {e}")
            if attempt < retries:
                wait_s = attempt * 6
                print(f"  [YouTube] Network error on {label} (attempt {attempt}/{retries}); retrying in {wait_s}s...")
                time.sleep(wait_s)
                continue
            raise last_err from e
    raise last_err or YouTubeAPIError(f"Request failed on {label}")


def get_access_token(
    client_id: str | None = None,
    client_secret: str | None = None,
    refresh_token: str | None = None,
) -> str:
    """Exchange a saved Google OAuth 2.0 refresh token for a fresh access token."""
    cid = (client_id or os.environ.get("YOUTUBE_CLIENT_ID", "")).strip()
    csec = (client_secret or os.environ.get("YOUTUBE_CLIENT_SECRET", "")).strip()
    rtok = (refresh_token or os.environ.get("YOUTUBE_REFRESH_TOKEN", "")).strip()
    if not (cid and csec and rtok):
        raise YouTubeAPIError(
            "Missing YouTube OAuth credentials. Set YOUTUBE_CLIENT_ID, YOUTUBE_CLIENT_SECRET, "
            "and YOUTUBE_REFRESH_TOKEN in GitHub Secrets."
        )

    payload = urllib.parse.urlencode(
        {
            "client_id": cid,
            "client_secret": csec,
            "refresh_token": rtok,
            "grant_type": "refresh_token",
        }
    ).encode("utf-8")

    try:
        _, _, body = _http_request(
            OAUTH_TOKEN_URL,
            method="POST",
            data=payload,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            timeout=45,
            retries=3,
            safe_label="POST oauth2/token",
        )
    except YouTubeAPIError as e:
        if "invalid_grant" in str(e):
            raise YouTubeAPIError(
                f"YouTube OAuth refresh token was rejected ({e}). "
                "Common causes: (1) Access token (ya29...) or auth code (4/...) was saved instead of Refresh token (1//...), "
                "(2) 'Use your own OAuth credentials' wasn't checked in OAuth Playground gear icon, or "
                "(3) OAuth Consent Screen is still in Testing mode.",
                status_code=e.status_code,
            ) from e
        raise

    parsed = json.loads(body.decode("utf-8"))
    token = str(parsed.get("access_token", "")).strip()
    if not token:
        raise YouTubeAPIError("OAuth token endpoint did not return an access_token.")
    return token


def _wait_for_video_processing(
    video_id: str,
    access_token: str,
    max_wait_sec: int = 120,
    poll_interval_sec: int = 5,
) -> str:
    """
    Poll videos.list(part=processingDetails,status) until processing finishes.
    YouTube Data API v3 requires Shorts processing to finish before thumbnails.set is called.
    Returns one of: 'succeeded', 'failed', 'timeout', or 'unverified_scope'.
    """
    params = urllib.parse.urlencode({"part": "processingDetails,status", "id": video_id})
    url = f"{YOUTUBE_VIDEOS_URL}?{params}"
    headers = {"Authorization": f"Bearer {access_token}"}

    deadline = time.time() + max_wait_sec
    attempt = 0
    while time.time() < deadline:
        attempt += 1
        try:
            _, _, body = _http_request(
                url,
                method="GET",
                headers=headers,
                timeout=30,
                retries=2,
                safe_label="GET youtube/v3/videos",
            )
        except YouTubeAPIError as e:
            if e.status_code == 403:
                print(
                    "  [YouTube] Token lacks read scope (youtube.force-ssl) for processing status polling; "
                    "waiting 20s before uploading custom thumbnail..."
                )
                time.sleep(20)
                return "unverified_scope"
            raise

        data = json.loads(body.decode("utf-8"))
        items = data.get("items") or []
        if items:
            proc = items[0].get("processingDetails") or {}
            status = items[0].get("status") or {}
            proc_status = str(proc.get("processingStatus") or "").lower()
            upload_status = str(status.get("uploadStatus") or "").lower()

            if proc_status == "succeeded" or upload_status == "processed":
                print(f"  [YouTube] Video {video_id} finished processing ({proc_status or upload_status}).")
                return "succeeded"
            if proc_status in {"failed", "terminated"} or upload_status in {"failed", "rejected"}:
                reason = proc.get("processingFailureReason") or status.get("rejectionReason") or proc_status
                print(f"  [YouTube] WARNING: Video {video_id} processing status={proc_status} ({reason})")
                return "failed"
            if attempt == 1 or attempt % 3 == 0:
                print(f"  [YouTube] Waiting for processing... (status={proc_status or upload_status or 'pending'})")
        time.sleep(poll_interval_sec)

    print(f"  [YouTube] Processing still ongoing after {max_wait_sec}s; attempting thumbnail upload anyway.")
    return "timeout"


def set_custom_thumbnail(video_id: str, cover_path: Path, access_token: str) -> bool:
    """Upload a custom JPEG/PNG thumbnail to an uploaded YouTube Short."""
    if not cover_path or not cover_path.exists():
        return False

    img_bytes = cover_path.read_bytes()
    ext = cover_path.suffix.lower()
    mime = "image/png" if ext == ".png" else "image/jpeg"
    params = urllib.parse.urlencode({"videoId": video_id, "uploadType": "media"})
    url = f"{YOUTUBE_UPLOAD_THUMBNAIL_URL}?{params}"

    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": mime,
        "Content-Length": str(len(img_bytes)),
    }

    _, _, body = _http_request(
        url,
        method="POST",
        data=img_bytes,
        headers=headers,
        timeout=90,
        retries=3,
        safe_label="POST youtube/v3/thumbnails/set",
    )
    resp = json.loads(body.decode("utf-8")) if body else {}
    items = resp.get("items") or []
    print(f"  [YouTube] Custom thumbnail applied to {video_id} ({cover_path.name}, {len(img_bytes) // 1024} KB).")
    return bool(items) or True


def build_video_metadata(
    title: str,
    description: str,
    tags: list[str] | None = None,
    category_id: str = "27",
    privacy_status: str = "public",
    made_for_kids: bool = False,
    default_language: str = "bn",
    default_audio_language: str | None = None,
) -> dict:
    """Build sanitized YouTube videos.insert snippet + status payload."""
    valid_privacy = {"public", "unlisted", "private"}
    privacy = (privacy_status or "public").strip().lower()
    if privacy not in valid_privacy:
        privacy = "public"

    snippet: dict = {
        "title": sanitize_title(title, ensure_shorts_tag=True),
        "description": sanitize_description(description),
        "categoryId": str(category_id),
        "defaultLanguage": default_language,
    }
    if default_audio_language:
        snippet["defaultAudioLanguage"] = default_audio_language
    clean_tags = sanitize_tags(tags)
    if clean_tags:
        snippet["tags"] = clean_tags

    status = {
        "privacyStatus": privacy,
        "selfDeclaredMadeForKids": bool(made_for_kids),
        "embeddable": True,
        "publicStatsViewable": True,
    }
    return {"snippet": snippet, "status": status}


def upload_youtube_short(
    video_path: Path,
    title: str,
    description: str,
    tags: list[str] | None = None,
    category_id: str = "27",
    privacy_status: str | None = None,
    made_for_kids: bool = False,
    cover_path: Path | None = None,
    default_language: str = "bn",
    default_audio_language: str | None = None,
    dry_run: bool = False,
) -> dict:
    """
    Upload a vertical MP4 Short to YouTube via official resumable upload, wait for processing,
    and attach a custom JPEG thumbnail if cover_path is provided.
    """
    video_path = Path(video_path)
    if not video_path.exists():
        raise FileNotFoundError(f"Video file not found: {video_path}")

    cover = Path(cover_path) if cover_path else None
    if cover and not cover.exists():
        print(f"  [YouTube] Note: cover thumbnail not found at {cover}; proceeding without custom thumbnail.")
        cover = None

    effective_privacy = (
        privacy_status
        or os.environ.get("YOUTUBE_PRIVACY_STATUS", "public")
        or "public"
    ).strip().lower()

    metadata = build_video_metadata(
        title=title,
        description=description,
        tags=tags,
        category_id=category_id,
        privacy_status=effective_privacy,
        made_for_kids=made_for_kids,
        default_language=default_language,
        default_audio_language=default_audio_language,
    )

    video_size = video_path.stat().st_size
    if dry_run:
        return {
            "dry_run": True,
            "video": str(video_path),
            "video_bytes": video_size,
            "cover": str(cover) if cover else None,
            "metadata": metadata,
        }

    print(f"\n[YouTube] Uploading Short: {video_path.name} ({video_size / (1024 * 1024):.2f} MB)")
    print(f"  [YouTube] Title: {metadata['snippet']['title']}")
    print(
        f"  [YouTube] Privacy: {metadata['status']['privacyStatus']} | "
        f"Made for Kids: {metadata['status']['selfDeclaredMadeForKids']} | "
        f"Category: {metadata['snippet']['categoryId']}"
    )

    access_token = get_access_token()

    # Step 1: Initiate resumable upload session
    init_params = urllib.parse.urlencode({"uploadType": "resumable", "part": "snippet,status"})
    init_url = f"{YOUTUBE_UPLOAD_VIDEO_URL}?{init_params}"
    meta_bytes = json.dumps(metadata, ensure_ascii=False).encode("utf-8")
    init_headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json; charset=UTF-8",
        "Content-Length": str(len(meta_bytes)),
        "X-Upload-Content-Length": str(video_size),
        "X-Upload-Content-Type": "video/mp4",
    }

    _, resp_headers, _ = _http_request(
        init_url,
        method="POST",
        data=meta_bytes,
        headers=init_headers,
        timeout=60,
        retries=3,
        safe_label="POST youtube/v3/videos (init resumable)",
    )
    upload_session_url = resp_headers.get("location", "").strip()
    if not upload_session_url:
        raise YouTubeAPIError("YouTube resumable upload init did not return a Location upload URL.")

    # Step 2: Upload the MP4 binary bytes to the resumable session URL
    video_bytes = video_path.read_bytes()
    put_headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "video/mp4",
        "Content-Length": str(len(video_bytes)),
    }
    _, _, upload_body = _http_request(
        upload_session_url,
        method="PUT",
        data=video_bytes,
        headers=put_headers,
        timeout=300,
        retries=3,
        safe_label="PUT youtube/v3/videos (media bytes)",
    )
    upload_resp = json.loads(upload_body.decode("utf-8"))
    video_id = str(upload_resp.get("id", "")).strip()
    if not video_id:
        raise YouTubeAPIError(f"YouTube upload response missing video id: {upload_resp}")

    youtube_url = f"https://youtube.com/shorts/{video_id}"
    print(f"  [YouTube] Uploaded successfully! Video ID: {video_id} -> {youtube_url}")

    # Step 3: Wait for video processing & set custom thumbnail (non-fatal if channel unverified)
    thumbnail_set = False
    thumbnail_warning = None
    if cover is not None:
        try:
            proc_result = _wait_for_video_processing(video_id, access_token)
            if proc_result != "failed":
                thumbnail_set = set_custom_thumbnail(video_id, cover, access_token)
        except YouTubeAPIError as e:
            if e.status_code == 403:
                thumbnail_warning = (
                    "Custom thumbnail skipped (HTTP 403): verify your YouTube channel phone number "
                    "at https://www.youtube.com/verify and ensure scope youtube.force-ssl is authorized."
                )
            else:
                thumbnail_warning = f"Custom thumbnail skipped: {e}"
            print(f"  [YouTube] WARNING: {thumbnail_warning}")

    result = {
        "youtube_id": video_id,
        "youtube_url": youtube_url,
        "privacy_status": metadata["status"]["privacyStatus"],
        "made_for_kids": metadata["status"]["selfDeclaredMadeForKids"],
        "thumbnail_set": thumbnail_set,
    }
    if thumbnail_warning:
        result["thumbnail_warning"] = thumbnail_warning
    return result


def main():
    parser = argparse.ArgumentParser(description="Upload a vertical MP4 Short + custom thumbnail to YouTube")
    parser.add_argument("--video", required=True, help="Path to local MP4 file")
    parser.add_argument("--title", required=True, help="Short title (auto-trimmed to <=100 chars + #Shorts)")
    parser.add_argument("--description", default="", help="Video description text")
    parser.add_argument("--description-file", default="", help="Optional path to caption/description text file")
    parser.add_argument("--tags", default="", help="Comma-separated list of tags")
    parser.add_argument("--category-id", default="27", help="YouTube categoryId (27=Education, 22=People & Blogs)")
    parser.add_argument("--privacy", default="", help="public | unlisted | private (default: env or public)")
    parser.add_argument("--made-for-kids", action="store_true", help="Mark selfDeclaredMadeForKids=true")
    parser.add_argument("--cover", default="", help="Optional path to custom JPEG/PNG thumbnail")
    parser.add_argument("--lang", default="bn", help="Default metadata language code (default: bn)")
    parser.add_argument("--audio-lang", default="", help="Optional default audio language code (e.g. bn, en)")
    parser.add_argument("--dry-run", action="store_true", help="Validate inputs & print metadata JSON without uploading")
    args = parser.parse_args()

    desc = args.description
    if args.description_file:
        desc = Path(args.description_file).read_text(encoding="utf-8").strip()

    tags = [t.strip() for t in args.tags.split(",") if t.strip()] if args.tags else None
    res = upload_youtube_short(
        video_path=Path(args.video),
        title=args.title,
        description=desc,
        tags=tags,
        category_id=args.category_id,
        privacy_status=args.privacy or None,
        made_for_kids=args.made_for_kids,
        cover_path=Path(args.cover) if args.cover else None,
        default_language=args.lang,
        default_audio_language=args.audio_lang or None,
        dry_run=args.dry_run,
    )
    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
