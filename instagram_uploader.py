#!/usr/bin/env python3
"""
Official Meta Instagram Graph API Resumable Reels Uploader.
Uploads local MP4 reels directly to Meta's rupload.facebook.com endpoint (no external hosting needed),
polls processing status until FINISHED, and publishes the Reel with caption.

Required environment variables:
  IG_USER_ID       - Instagram Business Account ID (numeric)
  IG_ACCESS_TOKEN  - Meta Graph API Access Token with instagram_basic & instagram_content_publish
Optional:
  IG_API_VERSION   - Graph API version (default: v25.0)
"""

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

DEFAULT_API_VERSION = os.environ.get("IG_API_VERSION", "v25.0")


class InstagramAPIError(RuntimeError):
    pass


def api_request(
    url: str,
    method: str = "GET",
    data: bytes | None = None,
    headers: dict | None = None,
    timeout: int = 120,
    retries: int = 3,
) -> dict:
    last_err: Exception | None = None
    for attempt in range(1, retries + 1):
        req = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                body = resp.read().decode("utf-8")
                return json.loads(body) if body else {}
        except urllib.error.HTTPError as e:
            err_body = e.read().decode("utf-8", errors="replace")
            last_err = InstagramAPIError(f"HTTP {e.code} on {method} {url}: {err_body}")
            if e.code >= 500 and attempt < retries:
                wait_s = attempt * 6
                print(f"  Meta transient HTTP {e.code} (attempt {attempt}/{retries}); retrying in {wait_s}s...")
                time.sleep(wait_s)
                continue
            raise last_err from e
        except urllib.error.URLError as e:
            last_err = InstagramAPIError(f"Network error on {method} {url}: {e}")
            if attempt < retries:
                wait_s = attempt * 6
                print(f"  Network error (attempt {attempt}/{retries}); retrying in {wait_s}s...")
                time.sleep(wait_s)
                continue
            raise last_err from e
    raise last_err or InstagramAPIError(f"Request failed: {method} {url}")


_DETECTED_HOST: str | None = None


def get_graph_host(token: str) -> str:
    """Use graph.instagram.com for Instagram Login tokens (IG...) and graph.facebook.com for Facebook tokens (EAA...)."""
    override = os.environ.get("IG_GRAPH_HOST", "").strip()
    if override:
        return override.rstrip("/")
    if _DETECTED_HOST:
        return _DETECTED_HOST
    if token.startswith("IG"):
        return "https://graph.instagram.com"
    return "https://graph.facebook.com"


def resolve_ig_user_id(token: str, api_version: str = DEFAULT_API_VERSION) -> str:
    """Automatically look up the Instagram Professional Account ID from any Meta token type."""
    global _DETECTED_HOST
    diagnostics = []

    # 1. Try Instagram Login API (graph.instagram.com/me) if token starts with IG
    if token.startswith("IG"):
        params = urllib.parse.urlencode({"fields": "user_id,id,username", "access_token": token})
        res = api_request(f"https://graph.instagram.com/{api_version}/me?{params}")
        uid = str(res.get("user_id") or res.get("id") or "").strip()
        if uid:
            _DETECTED_HOST = "https://graph.instagram.com"
            print(f"Auto-detected Instagram account via graph.instagram.com: @{res.get('username', '?')} (ID: {uid})")
            return uid
        diagnostics.append(f"graph.instagram.com/me returned keys={list(res.keys())}")

    # 2. Try Facebook User/System User token: /me/accounts
    try:
        params = urllib.parse.urlencode({
            "fields": "id,name,instagram_business_account,connected_instagram_account",
            "access_token": token,
        })
        res = api_request(f"https://graph.facebook.com/{api_version}/me/accounts?{params}")
        pages = res.get("data", [])
        for page in pages:
            ig_acc = page.get("instagram_business_account") or page.get("connected_instagram_account") or {}
            if ig_acc.get("id"):
                uid = str(ig_acc["id"])
                _DETECTED_HOST = "https://graph.facebook.com"
                print(f"Auto-detected Instagram account via Page '{page.get('name', '?')}' (ID: {uid})")
                return uid
        page_names = [p.get("name", "?") for p in pages]
        diagnostics.append(f"/me/accounts found {len(pages)} page(s) {page_names}, none with linked Instagram Business/Creator account")
    except InstagramAPIError as e:
        diagnostics.append(f"/me/accounts failed: {e}")

    # 3. Try Facebook Page Access Token directly: /me?fields=instagram_business_account
    try:
        params = urllib.parse.urlencode({
            "fields": "id,name,instagram_business_account,connected_instagram_account",
            "access_token": token,
        })
        me = api_request(f"https://graph.facebook.com/{api_version}/me?{params}")
        ig_acc = me.get("instagram_business_account") or me.get("connected_instagram_account") or {}
        if ig_acc.get("id"):
            uid = str(ig_acc["id"])
            _DETECTED_HOST = "https://graph.facebook.com"
            print(f"Auto-detected Instagram account via Page token '{me.get('name', '?')}' (ID: {uid})")
            return uid
        diagnostics.append(f"graph.facebook.com/me returned id={me.get('id')} name={me.get('name')!r}, no instagram_business_account")
    except InstagramAPIError as e:
        diagnostics.append(f"graph.facebook.com/me failed: {e}")

    # 3b. Try Business Portfolio / System User assets: /me/businesses
    try:
        params = urllib.parse.urlencode({
            "fields": "id,name,instagram_accounts{id,username},owned_instagram_accounts{id,username},owned_pages{id,name,instagram_business_account,connected_instagram_account}",
            "access_token": token,
        })
        biz_res = api_request(f"https://graph.facebook.com/{api_version}/me/businesses?{params}")
        for biz in biz_res.get("data", []):
            for key in ("instagram_accounts", "owned_instagram_accounts"):
                for ig in (biz.get(key) or {}).get("data", []):
                    if ig.get("id"):
                        uid = str(ig["id"])
                        _DETECTED_HOST = "https://graph.facebook.com"
                        print(f"Auto-detected Instagram account via Business '{biz.get('name', '?')}': @{ig.get('username', '?')} (ID: {uid})")
                        return uid
            for page in (biz.get("owned_pages") or {}).get("data", []):
                ig_acc = page.get("instagram_business_account") or page.get("connected_instagram_account") or {}
                if ig_acc.get("id"):
                    uid = str(ig_acc["id"])
                    _DETECTED_HOST = "https://graph.facebook.com"
                    print(f"Auto-detected Instagram account via Business Page '{page.get('name', '?')}' (ID: {uid})")
                    return uid
        diagnostics.append(f"/me/businesses returned {len(biz_res.get('data', []))} business(es)")
    except InstagramAPIError as e:
        diagnostics.append(f"/me/businesses failed: {e}")

    # 4. Fallback: try graph.instagram.com/me even if token didn't start with IG
    if not token.startswith("IG"):
        try:
            params = urllib.parse.urlencode({"fields": "user_id,id,username", "access_token": token})
            res = api_request(f"https://graph.instagram.com/{api_version}/me?{params}")
            uid = str(res.get("user_id") or res.get("id") or "").strip()
            if uid:
                _DETECTED_HOST = "https://graph.instagram.com"
                print(f"Auto-detected Instagram account via graph.instagram.com: @{res.get('username', '?')} (ID: {uid})")
                return uid
        except InstagramAPIError as e:
            diagnostics.append(f"graph.instagram.com/me fallback failed: {e}")

    token_hint = f"prefix={token[:3]}... len={len(token)}"
    raise InstagramAPIError(
        f"Could not auto-detect IG_USER_ID ({token_hint}). Diagnostics: " + " | ".join(diagnostics)
    )


def check_publishing_limit(ig_user_id: str, token: str, api_version: str = DEFAULT_API_VERSION) -> dict:
    host = get_graph_host(token)
    params = urllib.parse.urlencode({
        "fields": "config,quota_usage",
        "access_token": token,
    })
    url = f"{host}/{api_version}/{ig_user_id}/content_publishing_limit?{params}"
    return api_request(url)


def create_resumable_reel_container(
    ig_user_id: str,
    token: str,
    caption: str,
    share_to_feed: bool = True,
    audio_name: str = "Islamic Background Tune",
    cover_url: str = "",
    thumb_offset: int | None = None,
    api_version: str = DEFAULT_API_VERSION,
) -> tuple[str, str]:
    """Step 1: Initialize resumable REELS container with custom cover_url or thumb_offset."""
    host = get_graph_host(token)
    url = f"{host}/{api_version}/{ig_user_id}/media"

    def post_container(include_audio: bool, use_cover_url: bool) -> dict:
        params = {
            "media_type": "REELS",
            "upload_type": "resumable",
            "caption": caption,
            "share_to_feed": "true" if share_to_feed else "false",
            "access_token": token,
        }
        if include_audio and audio_name:
            params["audio_name"] = audio_name
        if use_cover_url and cover_url:
            params["cover_url"] = cover_url
        elif thumb_offset is not None and thumb_offset >= 0:
            params["thumb_offset"] = str(int(thumb_offset))
        payload = urllib.parse.urlencode(params).encode("utf-8")
        return api_request(
            url,
            method="POST",
            data=payload,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )

    use_cover = bool(cover_url)
    try:
        res = post_container(include_audio=bool(audio_name), use_cover_url=use_cover)
    except InstagramAPIError as e:
        if audio_name and "HTTP 500" in str(e):
            print("  Meta returned HTTP 500 with audio_name; retrying without audio_name...")
            try:
                res = post_container(include_audio=False, use_cover_url=use_cover)
            except InstagramAPIError as e2:
                if use_cover:
                    print(f"  Meta rejected cover_url ({e2}); retrying with thumb_offset fallback...")
                    res = post_container(include_audio=False, use_cover_url=False)
                else:
                    raise
        elif use_cover:
            print(f"  Meta rejected cover_url ({e}); retrying with thumb_offset fallback...")
            res = post_container(include_audio=bool(audio_name), use_cover_url=False)
        else:
            raise

    container_id = res.get("id")
    upload_uri = res.get("uri") or f"https://rupload.facebook.com/ig-api-upload/{api_version}/{container_id}"
    if not container_id:
        raise InstagramAPIError(f"Failed to create container: {res}")
    return container_id, upload_uri


def upload_video_binary(upload_uri: str, token: str, video_path: Path) -> dict:
    """Step 2: Upload raw MP4 binary directly to Meta rupload.facebook.com."""
    video_bytes = video_path.read_bytes()
    headers = {
        "Authorization": f"OAuth {token}",
        "offset": "0",
        "file_size": str(len(video_bytes)),
        "Content-Type": "application/octet-stream",
    }
    return api_request(upload_uri, method="POST", data=video_bytes, headers=headers, timeout=300)


def wait_for_container_ready(
    container_id: str,
    token: str,
    api_version: str = DEFAULT_API_VERSION,
    max_wait_sec: int = 300,
) -> dict:
    """Step 3: Poll container processing status until FINISHED."""
    host = get_graph_host(token)
    start = time.time()
    delay = 5
    while time.time() - start < max_wait_sec:
        params = urllib.parse.urlencode({
            "fields": "status_code,status",
            "access_token": token,
        })
        url = f"{host}/{api_version}/{container_id}?{params}"
        res = api_request(url)
        code = res.get("status_code", "")
        print(f"  Container {container_id} status: {code}")
        if code == "FINISHED":
            return res
        if code in ("ERROR", "EXPIRED"):
            raise InstagramAPIError(f"Container processing failed: {res}")
        time.sleep(delay)
        delay = min(15, delay + 2)
    raise InstagramAPIError(f"Timed out after {max_wait_sec}s waiting for container {container_id}")


def publish_container(ig_user_id: str, token: str, container_id: str, api_version: str = DEFAULT_API_VERSION) -> str:
    """Step 4: Publish the processed Reel container."""
    host = get_graph_host(token)
    url = f"{host}/{api_version}/{ig_user_id}/media_publish"
    payload = urllib.parse.urlencode({
        "creation_id": container_id,
        "access_token": token,
    }).encode("utf-8")
    res = api_request(url, method="POST", data=payload, headers={"Content-Type": "application/x-www-form-urlencoded"})
    media_id = res.get("id")
    if not media_id:
        raise InstagramAPIError(f"Failed to publish container {container_id}: {res}")
    return media_id


def log_token_permissions(token: str, api_version: str = DEFAULT_API_VERSION) -> list[str]:
    """Safely log permission names granted to the token (never logs token value)."""
    host = get_graph_host(token)
    if host != "https://graph.facebook.com":
        return []
    try:
        params = urllib.parse.urlencode({"access_token": token})
        res = api_request(f"{host}/{api_version}/me/permissions?{params}", retries=1)
        perms = [
            f"{p.get('permission')}={p.get('status')}"
            for p in res.get("data", [])
        ]
        print(f"Token permissions: {', '.join(perms) if perms else '(none returned)'}")
        return [p.get("permission", "") for p in res.get("data", []) if p.get("status") == "granted"]
    except InstagramAPIError as e:
        print(f"Note: could not inspect /me/permissions ({e})")
        return []


def upload_temp_github_release_asset(video_path: Path) -> tuple[str, str] | None:
    """
    When running inside GitHub Actions on a public repo, upload the MP4 to a rolling
    'temp-upload' GitHub Release so Meta can fetch it via standard video_url.
    Returns (public_url, asset_name) or None if unavailable.
    """
    repo = os.environ.get("GITHUB_REPOSITORY", "").strip()
    gh_token = os.environ.get("GH_TOKEN", "") or os.environ.get("GITHUB_TOKEN", "")
    if not repo or not gh_token:
        return None

    import subprocess

    tag = "temp-upload"
    asset_name = f"{int(time.time())}_{video_path.name}"
    tmp_copy = video_path.parent / asset_name
    tmp_copy.write_bytes(video_path.read_bytes())

    try:
        # Ensure rolling release exists
        chk = subprocess.run(["gh", "release", "view", tag, "-R", repo], capture_output=True, text=True)
        if chk.returncode != 0:
            subprocess.run(
                ["gh", "release", "create", tag, "-R", repo, "--title", "Temporary Upload Buffer", "--notes", "Auto-cleaned temporary Reel buffer"],
                check=True,
                capture_output=True,
                text=True,
            )
        subprocess.run(
            ["gh", "release", "upload", tag, str(tmp_copy), "-R", repo, "--clobber"],
            check=True,
            capture_output=True,
            text=True,
        )
        public_url = f"https://github.com/{repo}/releases/download/{tag}/{urllib.parse.quote(asset_name)}"
        return public_url, asset_name
    finally:
        if tmp_copy.exists():
            tmp_copy.unlink()


def prune_old_temp_release_assets(max_age_sec: int = 7200):
    """Remove temp-upload release assets older than max_age_sec (default 2h) so Meta/Make always has time to fetch."""
    repo = os.environ.get("GITHUB_REPOSITORY", "").strip()
    if not repo:
        return
    import subprocess
    res = subprocess.run(
        ["gh", "release", "view", "temp-upload", "-R", repo, "--json", "assets"],
        capture_output=True,
        text=True,
    )
    if res.returncode != 0 or not res.stdout.strip():
        return
    now = int(time.time())
    try:
        assets = json.loads(res.stdout).get("assets", [])
    except json.JSONDecodeError:
        return
    for asset in assets:
        name = asset.get("name", "")
        prefix = name.split("_", 1)[0]
        if prefix.isdigit() and (now - int(prefix)) > max_age_sec:
            subprocess.run(
                ["gh", "release", "delete-asset", "temp-upload", name, "-R", repo, "-y"],
                capture_output=True,
                text=True,
            )


def upload_via_webhook(
    video_path: Path,
    caption: str,
    webhook_url: str,
    hadith_id: str = "",
    source: str = "",
    cover_path: Path | None = None,
    thumb_offset_ms: int | None = None,
) -> dict:
    """
    Publish Reel through a Make.com (or Zapier/n8n) Custom Webhook.
    Hosts the MP4 (and optional JPEG cover thumbnail) temporarily on the repo's
    rolling 'temp-upload' GitHub Release (kept for 2 hours so Make + Instagram finish downloading cleanly).
    """
    if not video_path.exists():
        raise FileNotFoundError(f"Video not found: {video_path}")

    print(f"1/2 Hosting {video_path.name} ({video_path.stat().st_size / (1024 * 1024):.2f} MB) on temporary public URL...")
    uploaded = upload_temp_github_release_asset(video_path)
    if not uploaded:
        raise InstagramAPIError(
            "Cannot host temporary video_url: GITHUB_REPOSITORY and GH_TOKEN must be set (automatic in GitHub Actions)."
        )
    public_url, asset_name = uploaded
    print(f"  Public video_url: {public_url}")

    cover_url = ""
    if cover_path and cover_path.exists():
        try:
            cover_uploaded = upload_temp_github_release_asset(cover_path)
            if cover_uploaded:
                cover_url, _ = cover_uploaded
                print(f"  Public cover_url: {cover_url}")
        except Exception as e:
            print(f"  Warning: could not host cover thumbnail ({e}); continuing without cover_url...")

    payload_obj = {
        "video_url": public_url,
        "caption": caption,
        "hadith_id": hadith_id,
        "source": source,
        "filename": video_path.name,
    }
    if cover_url:
        payload_obj["cover_url"] = cover_url
    if thumb_offset_ms is not None and thumb_offset_ms >= 0:
        payload_obj["thumb_offset_ms"] = int(thumb_offset_ms)

    payload = json.dumps(payload_obj, ensure_ascii=False).encode("utf-8")

    print("2/2 Sending Reel payload to Make.com webhook...")
    req = urllib.request.Request(
        webhook_url.strip(),
        data=payload,
        headers={"Content-Type": "application/json", "User-Agent": "IslamicHadithReelsBot/1.0"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            status = resp.status
            body = resp.read().decode("utf-8", errors="replace").strip()
            print(f"  Webhook HTTP {status}: {body[:200]}")
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="replace")
        raise InstagramAPIError(f"Webhook HTTP {e.code}: {err_body}") from e
    except urllib.error.URLError as e:
        raise InstagramAPIError(f"Webhook network error: {e}") from e

    # Prune old temp assets from earlier runs (keeps current assets alive for 2h)
    prune_old_temp_release_assets(max_age_sec=7200)
    return {
        "webhook_status": status,
        "video_url": public_url,
        "cover_url": cover_url,
        "asset_name": asset_name,
        "media_id": f"make:{asset_name}",
    }


def delete_temp_github_release_asset(asset_name: str):
    repo = os.environ.get("GITHUB_REPOSITORY", "").strip()
    if not repo or not asset_name:
        return
    import subprocess
    subprocess.run(
        ["gh", "release", "delete-asset", "temp-upload", asset_name, "-R", repo, "-y"],
        capture_output=True,
        text=True,
    )


def create_url_reel_container(
    ig_user_id: str,
    token: str,
    video_url: str,
    caption: str,
    share_to_feed: bool = True,
    cover_url: str = "",
    thumb_offset: int | None = None,
    api_version: str = DEFAULT_API_VERSION,
) -> str:
    """Alternative Step 1: Create REELS container from a public HTTPS video_url."""
    host = get_graph_host(token)
    url = f"{host}/{api_version}/{ig_user_id}/media"

    def post_container(use_cover_url: bool) -> dict:
        params = {
            "media_type": "REELS",
            "video_url": video_url,
            "caption": caption,
            "share_to_feed": "true" if share_to_feed else "false",
            "access_token": token,
        }
        if use_cover_url and cover_url:
            params["cover_url"] = cover_url
        elif thumb_offset is not None and thumb_offset >= 0:
            params["thumb_offset"] = str(int(thumb_offset))
        payload = urllib.parse.urlencode(params).encode("utf-8")
        return api_request(
            url,
            method="POST",
            data=payload,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )

    use_cover = bool(cover_url)
    try:
        res = post_container(use_cover_url=use_cover)
    except InstagramAPIError as e:
        if use_cover:
            print(f"  Meta rejected cover_url on video_url container ({e}); retrying with thumb_offset fallback...")
            res = post_container(use_cover_url=False)
        else:
            raise

    container_id = res.get("id")
    if not container_id:
        raise InstagramAPIError(f"Failed to create video_url container: {res}")
    return container_id


def upload_reel(
    video_path: Path,
    caption: str,
    ig_user_id: str | None = None,
    token: str | None = None,
    share_to_feed: bool = True,
    audio_name: str = "Islamic Background Tune",
    cover_path: Path | None = None,
    thumb_offset_ms: int | None = None,
    api_version: str = DEFAULT_API_VERSION,
) -> dict:
    token = (token or os.environ.get("IG_ACCESS_TOKEN", "")).strip()
    ig_user_id = (ig_user_id or os.environ.get("IG_USER_ID", "")).strip()

    if not token:
        raise InstagramAPIError("Missing IG_ACCESS_TOKEN environment variable.")
    if not video_path.exists():
        raise FileNotFoundError(f"Video not found: {video_path}")

    log_token_permissions(token, api_version)

    if not ig_user_id or ig_user_id.lower() == "me":
        ig_user_id = resolve_ig_user_id(token, api_version)

    # Check daily publishing limit first
    try:
        limit_info = check_publishing_limit(ig_user_id, token, api_version)
        data = (limit_info.get("data") or [{}])[0]
        used = data.get("quota_usage", 0)
        total = data.get("config", {}).get("quota_total", 100)
        print(f"Instagram 24h publishing quota: {used}/{total}")
        if total and used >= total:
            raise InstagramAPIError(f"Daily Instagram publishing quota reached ({used}/{total}).")
    except InstagramAPIError as e:
        print(f"Warning: could not check publishing limit ({e}); continuing...")

    # Host custom JPEG thumbnail on rolling temp-upload release when running in GitHub Actions
    cover_url = ""
    hosted_cover = False
    if cover_path and cover_path.exists():
        try:
            cover_uploaded = upload_temp_github_release_asset(cover_path)
            if cover_uploaded:
                cover_url, _ = cover_uploaded
                hosted_cover = True
                print(f"Hosted custom cover thumbnail ({cover_path.stat().st_size / 1024:.1f} KB): {cover_url}")
            else:
                print(f"Note: GITHUB_REPOSITORY/GH_TOKEN not set; using thumb_offset={thumb_offset_ms}ms fallback.")
        except Exception as e:
            print(f"Warning: could not host cover thumbnail ({e}); using thumb_offset={thumb_offset_ms}ms fallback.")

    def create_and_process(active_cover_url: str, active_thumb_offset: int | None) -> tuple[str, str]:
        temp_video_asset = ""
        thumb_desc = f"cover_url" if active_cover_url else (f"thumb_offset={active_thumb_offset}ms" if active_thumb_offset is not None else "default")
        print(f"1/4 Creating resumable REELS container on {get_graph_host(token)} for {video_path.name} (thumbnail: {thumb_desc})...")
        try:
            container_id, upload_uri = create_resumable_reel_container(
                ig_user_id=ig_user_id,
                token=token,
                caption=caption,
                share_to_feed=share_to_feed,
                audio_name=audio_name,
                cover_url=active_cover_url,
                thumb_offset=active_thumb_offset,
                api_version=api_version,
            )
            print(f"  Container ID: {container_id}")

            print(f"2/4 Uploading {video_path.stat().st_size / (1024 * 1024):.2f} MB binary to Meta...")
            up_res = upload_video_binary(upload_uri, token, video_path)
            print(f"  Upload response: {up_res}")
        except InstagramAPIError as e:
            if "HTTP 500" not in str(e):
                raise
            print("  Resumable upload returned HTTP 500; trying public video_url fallback via temporary GitHub Release...")
            uploaded = upload_temp_github_release_asset(video_path)
            if not uploaded:
                raise
            public_url, temp_video_asset = uploaded
            print(f"  Temp video URL ready: {public_url}")
            container_id = create_url_reel_container(
                ig_user_id=ig_user_id,
                token=token,
                video_url=public_url,
                caption=caption,
                share_to_feed=share_to_feed,
                cover_url=active_cover_url,
                thumb_offset=active_thumb_offset,
                api_version=api_version,
            )
            print(f"  Container ID (video_url): {container_id}")

        print("3/4 Waiting for Meta video processing...")
        wait_for_container_ready(container_id, token, api_version)
        return container_id, temp_video_asset

    temp_video_asset = ""
    used_cover_url = cover_url
    try:
        try:
            container_id, temp_video_asset = create_and_process(cover_url, thumb_offset_ms)
        except InstagramAPIError as e:
            # If Meta failed while fetching/processing cover_url asynchronously, retry once cleanly with thumb_offset
            if cover_url and "Container processing failed" in str(e):
                print(f"  Warning: container processing failed with cover_url ({e}); retrying with thumb_offset={thumb_offset_ms}ms...")
                if temp_video_asset:
                    delete_temp_github_release_asset(temp_video_asset)
                    temp_video_asset = ""
                used_cover_url = ""
                container_id, temp_video_asset = create_and_process("", thumb_offset_ms)
            else:
                raise

        print("4/4 Publishing Reel...")
        media_id = publish_container(ig_user_id, token, container_id, api_version)
        print(f"Published! Instagram Media ID: {media_id}")
        if hosted_cover:
            # Keep newly uploaded cover alive for 2h for Meta CDN; prune older temp assets
            prune_old_temp_release_assets(max_age_sec=7200)
        return {
            "container_id": container_id,
            "media_id": media_id,
            "cover_url": used_cover_url,
            "thumb_offset_ms": None if used_cover_url else thumb_offset_ms,
        }
    finally:
        if temp_video_asset:
            delete_temp_github_release_asset(temp_video_asset)


def main():
    parser = argparse.ArgumentParser(description="Upload an MP4 Reel to Instagram via Meta Graph API")
    parser.add_argument("--video", required=True, help="Path to 9:16 MP4 video")
    parser.add_argument("--caption-file", default="", help="Path to UTF-8 caption text file")
    parser.add_argument("--caption", default="", help="Direct caption text")
    parser.add_argument("--cover", default="", help="Optional path to 1080x1920 JPEG cover thumbnail")
    parser.add_argument("--thumb-offset-ms", type=int, default=None, help="Optional fallback video thumbnail offset in ms")
    parser.add_argument("--audio-name", default="Islamic Background Tune", help="Original audio label")
    parser.add_argument("--dry-run", action="store_true", help="Validate inputs without calling Meta API")
    args = parser.parse_args()

    video_path = Path(args.video)
    cover_path = Path(args.cover) if args.cover else None
    caption = Path(args.caption_file).read_text(encoding="utf-8").strip() if args.caption_file else args.caption

    if args.dry_run:
        if not video_path.exists():
            raise FileNotFoundError(video_path)
        if cover_path and not cover_path.exists():
            raise FileNotFoundError(cover_path)
        print(f"[DRY RUN] Would upload {video_path} ({video_path.stat().st_size / (1024*1024):.2f} MB)")
        if cover_path:
            print(f"[DRY RUN] Cover JPEG: {cover_path} ({cover_path.stat().st_size / 1024:.1f} KB)")
        if args.thumb_offset_ms is not None:
            print(f"[DRY RUN] Fallback thumb_offset: {args.thumb_offset_ms} ms")
        print(f"[DRY RUN] Caption ({len(caption)} chars):\n{caption[:200]}...")
        return

    res = upload_reel(
        video_path=video_path,
        caption=caption,
        audio_name=args.audio_name,
        cover_path=cover_path,
        thumb_offset_ms=args.thumb_offset_ms,
    )
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
