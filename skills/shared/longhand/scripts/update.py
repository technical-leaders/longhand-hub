#!/usr/bin/env python3
"""Update one persistent local Longhand SKILL.md from its official release."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import tempfile
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from uuid import uuid4

ORIGIN = "https://www.technical-leaders.com"
MANIFEST_URL = ORIGIN + "/downloads/longhand/latest.json"
SKILL_URL = ORIGIN + "/downloads/longhand/longhand.md"
MAX_MANIFEST = 16 * 1024
MAX_SKILL = 64 * 1024


def validate_url(url):
    parsed = urlsplit(url)
    if (parsed.scheme != "https" or parsed.netloc != "www.technical-leaders.com"
            or parsed.username or parsed.password or parsed.fragment):
        raise ValueError("Update URLs must stay on the official HTTPS origin.")
    return url


class OfficialRedirects(HTTPRedirectHandler):
    max_redirections = 5

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        validate_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch_bytes(url, limit):
    validate_url(url)
    request = Request(url, headers={"Cache-Control": "no-cache", "Accept": "application/json, text/plain, text/markdown"})
    with build_opener(OfficialRedirects()).open(request, timeout=20) as response:
        validate_url(response.geturl())
        if response.status != 200 or response.headers.get_content_type() == "text/html":
            raise ValueError("The update server did not return the requested release file.")
        content = response.read(limit + 1)
    if len(content) > limit:
        raise ValueError("The update file exceeds its size limit.")
    return content


def skill_metadata(content):
    text = content.decode("utf-8")
    match = re.match(r"\A---\r?\n([\s\S]*?)\r?\n---(?:\r?\n|$)", text)
    if not match:
        raise ValueError("Expected a Markdown skill with YAML frontmatter.")
    frontmatter = match.group(1)
    name = re.search(r"^name:\s*['\"]?([a-z0-9-]+)['\"]?\s*$", frontmatter, re.M)
    if not name or name.group(1) != "longhand":
        raise ValueError("The installed or downloaded skill is not Longhand.")
    metadata = re.search(r"^metadata:\s*\n((?:[ \t]+[^\n]*\n?)+)", frontmatter, re.M)
    version = re.search(r"^  version:\s*['\"]?(\d+\.\d+\.\d+)['\"]?\s*$", metadata.group(1), re.M) if metadata else None
    return version.group(1) if version else None


def version_tuple(version):
    if not isinstance(version, str) or not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise ValueError("The release version must be a three-part numeric version.")
    return tuple(int(part) for part in version.split("."))


def preserve_mode(handle, mode):
    if getattr(os, "fchmod", None) is not None:
        os.fchmod(handle.fileno(), mode)
    else:  # Windows exposes chmod but may not provide the descriptor variant.
        os.chmod(handle.name, mode)


def release(fetch):
    raw_manifest = fetch(MANIFEST_URL, MAX_MANIFEST)
    if not isinstance(raw_manifest, bytes) or len(raw_manifest) > MAX_MANIFEST:
        raise ValueError("Invalid update manifest size.")
    manifest = json.loads(raw_manifest)
    if not isinstance(manifest, dict) or manifest.get("schema_version") != 1 or manifest.get("name") != "longhand":
        raise ValueError("Invalid Longhand release manifest.")
    version = manifest.get("version")
    version_tuple(version)
    artifact = manifest.get("skill")
    if not isinstance(artifact, dict) or artifact.get("url") != SKILL_URL:
        raise ValueError("The release must use the official Longhand skill URL.")
    checksum, size = artifact.get("sha256"), artifact.get("bytes")
    if not isinstance(checksum, str) or not re.fullmatch(r"[a-f0-9]{64}", checksum):
        raise ValueError("Invalid skill checksum in the release manifest.")
    if type(size) is not int or not 0 < size <= MAX_SKILL:
        raise ValueError("Invalid skill size in the release manifest.")
    content = fetch(SKILL_URL, MAX_SKILL)
    if not isinstance(content, bytes) or len(content) != size or hashlib.sha256(content).hexdigest() != checksum:
        raise ValueError("The downloaded skill does not match its release checksum and size.")
    if skill_metadata(content) != version:
        raise ValueError("The downloaded skill version does not match the release manifest.")
    return version, content


def update_skill(skill_file, fetch=fetch_bytes):
    requested = Path(skill_file).expanduser()
    if not requested.is_absolute() or requested.name != "SKILL.md":
        raise ValueError("Choose the absolute path of the loaded Longhand SKILL.md.")
    target = requested.resolve(strict=True)
    if not target.is_file():
        raise ValueError("The chosen skill path is not a regular file.")
    original = target.read_bytes()
    installed_version = skill_metadata(original)
    original_stat = target.stat()
    version, content = release(fetch)
    if installed_version and version_tuple(version) < version_tuple(installed_version):
        raise ValueError("The server release is older than the installed skill; refusing a downgrade.")

    def unchanged():
        if requested.resolve(strict=True) != target:
            raise ValueError("The loaded skill path changed during the update. Reconcile it before retrying.")
        current = target.stat()
        fields = ("st_dev", "st_ino", "st_mtime_ns", "st_size", "st_mode")
        if any(getattr(current, field) != getattr(original_stat, field) for field in fields) or target.read_bytes() != original:
            raise ValueError("The skill changed during the update. Run the command again after reconciling it.")

    unchanged()
    if original == content:
        return {"status": "already current", "version": version, "path": str(target), "backup": None}

    temporary = None
    backup = target.with_name(target.name + ".longhand-" + uuid4().hex + ".bak")
    try:
        with tempfile.NamedTemporaryFile(prefix=".longhand-update-", dir=target.parent, delete=False) as handle:
            temporary = Path(handle.name)
            preserve_mode(handle, stat.S_IMODE(original_stat.st_mode))
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        unchanged()
        with backup.open("xb") as handle:
            preserve_mode(handle, stat.S_IMODE(original_stat.st_mode))
            handle.write(original)
            handle.flush()
            os.fsync(handle.fileno())
        unchanged()
        os.replace(temporary, target)
        temporary = None
        saved = target.read_bytes()
        if saved != content or skill_metadata(saved) != version:
            raise ValueError("Saved skill verification failed; previous instructions are backed up at " + str(backup))
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    return {"status": "installed", "version": version, "path": str(target), "backup": str(backup)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skill-file", required=True, help="Absolute path of the loaded persistent Longhand SKILL.md")
    args = parser.parse_args()
    try:
        result = update_skill(args.skill_file)
    except (ValueError, OSError, UnicodeError) as error:
        print("Longhand update failed: " + str(error), file=sys.stderr)
        return 1
    print("Longhand " + result["version"] + ": " + result["status"] + " on disk at " + result["path"])
    if result["backup"]:
        print("Previous skill saved at " + result["backup"])
    print("Use a new turn to load the updated skill. This command does not replace instructions already loaded in the current chat.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
