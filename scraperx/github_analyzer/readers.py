"""Anonymous, read-only GitHub file and organization lookups."""

from __future__ import annotations

import base64
import binascii
import hashlib
import re
from urllib.parse import parse_qs, quote, urlsplit

from scraperx.github_analyzer.core import InvalidRepoUrlError, parse_repo_url
from scraperx.github_analyzer.github_api import GithubAPI, GithubAPIError, GithubHTTPError, failure

_SHA = re.compile("[0-9a-f]{40}")
_ORG = re.compile("[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?")
_MAX_FILE = 1024 * 1024


def _range(lines: str, fragment: str) -> tuple[int, int | None]:
    if not lines and not fragment:
        return 1, None
    pattern = r"([1-9][0-9]{0,8})(?:-([1-9][0-9]{0,8}))?" if lines else r"L([1-9][0-9]{0,8})(?:-L([1-9][0-9]{0,8}))?"
    match = re.fullmatch(pattern, lines or fragment)
    if not match:
        raise InvalidRepoUrlError("expected --lines 2-5 or a GitHub line anchor such as #L2-L5")
    first, last = int(match[1]), int(match[2] or match[1])
    if last < first:
        raise InvalidRepoUrlError("line range ends before it starts")
    return first, last


def _decode_file(data: dict, path: str) -> str:
    if not isinstance(data, dict) or data.get("type") != "file" or data.get("submodule_git_url"):
        raise ValueError("not_regular_file")
    if data.get("path") != path or not isinstance(data.get("sha"), str) or not _SHA.fullmatch(data["sha"]):
        raise ValueError("identity_mismatch")
    size = data.get("size")
    if type(size) is not int or size < 0 or size > _MAX_FILE or data.get("encoding") != "base64":
        raise ValueError("unsupported_file")
    content = data.get("content")
    if not isinstance(content, str):
        raise ValueError("missing_content")
    try:
        raw = base64.b64decode(content.replace("\n", "").replace("\r", ""), validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError("invalid_content") from exc
    # Git's object ID covers the original bytes, including CRLF and the final newline.
    blob = hashlib.sha1(f"blob {len(raw)}\0".encode() + raw, usedforsecurity=False).hexdigest()
    if len(raw) != size or blob != data["sha"]:
        raise ValueError("identity_mismatch")
    if b"\0" in raw:
        raise ValueError("binary_file")
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError("invalid_utf8") from exc


def read_file(spec: str, *, ref: str = "", lines: str = "") -> dict:
    """Resolve a blob URL to a commit, then read and verify a UTF-8 file there."""
    target = parse_repo_url(spec, explicit_ref=ref)
    if not target.target.startswith("blob/") or not target.path:
        raise InvalidRepoUrlError("--file requires a github.com/OWNER/REPO/blob/REF/PATH URL")
    first, last = _range(lines, target.fragment)
    api = GithubAPI(token="")
    result = {
        "scope": "file",
        "repository": target.full_name,
        "ref": target.ref,
        "path": target.path,
        "status": "unavailable",
        "lines": [],
    }
    stage = "ref"
    try:
        commit = api.resolve_commit(target.owner, target.repo, target.ref)
        sha = commit.get("sha") if isinstance(commit, dict) else None
        if not isinstance(sha, str) or not _SHA.fullmatch(sha):
            return dict(result, reason="invalid_commit")
        if _SHA.fullmatch(target.ref.lower()) and target.ref.lower() != sha:
            return dict(result, reason="commit_mismatch")
        result["commit_sha"] = sha
        stage = "file"
        data = api.get_file(target.owner, target.repo, target.path, sha)
    except GithubAPIError as exc:
        if stage == "ref" and isinstance(exc, GithubHTTPError) and exc.code == 422:
            return dict(result, status="not_found", reason="invalid_or_missing_ref", stage=stage)
        status, reason = failure(exc)
        return dict(result, status=status, reason=reason, stage=stage)
    try:
        text = _decode_file(data, target.path)
    except ValueError as exc:
        return dict(result, reason=str(exc))
    parts = text.split("\n")
    if not parts[-1]:
        parts.pop()
    result.update(
        blob_sha=data["sha"],
        url=f"{target.url}/blob/{sha}/{quote(target.path)}",
        line_count=len(parts),
        size=data["size"],
    )
    if last is not None and last > len(parts):
        return dict(result, status="invalid_range", reason="line_out_of_range")
    selected = parts[first - 1 : last]
    result.update(
        status="ok",
        lines=[{"number": i, "text": line.removesuffix("\r")} for i, line in enumerate(selected, first)],
    )
    return result


def _more_pages(link: str, page: int) -> bool:
    """Inspect pagination metadata without following a remote URL."""
    if not link:
        return False
    entries = re.findall(r'<([^>]+)>\s*;\s*rel="([^"]+)"', link)
    if not entries or len(entries) != len(link.split(",")):
        raise ValueError("invalid_pagination")
    next_urls = [url for url, rel in entries if rel == "next"]
    if not next_urls:
        if not any(rel in {"prev", "first"} for _, rel in entries):
            raise ValueError("invalid_pagination")
        return False
    try:
        parsed = urlsplit(next_urls[0])
        pages = parse_qs(parsed.query).get("page")
    except ValueError as exc:
        raise ValueError("invalid_pagination") from exc
    if len(next_urls) != 1 or parsed.scheme != "https" or parsed.netloc != "api.github.com" or pages != [str(page + 1)]:
        raise ValueError("invalid_pagination")
    return True


def _public_repo(row: dict, org: str) -> dict:
    if not isinstance(row, dict) or row.get("private") is not False or row.get("visibility", "public") != "public":
        raise ValueError("invalid_public_record")
    ident, name = row.get("id"), row.get("full_name")
    if type(ident) is not int or ident < 1 or not isinstance(name, str):
        raise ValueError("invalid_public_record")
    if not re.fullmatch(re.escape(org) + r"/[a-zA-Z0-9_.-]{1,100}", name, re.ASCII | re.IGNORECASE):
        raise ValueError("unexpected_repository")
    return {"id": ident, "full_name": name, "url": "https://github.com/" + name}


def list_org_repos(org: str, *, per_page: int = 100, max_pages: int = 20) -> dict:
    """List public repositories in stable name order, retaining only validated pages."""
    if not _ORG.fullmatch(org):
        raise InvalidRepoUrlError("expected a GitHub organization login")
    if not 1 <= per_page <= 100 or not 1 <= max_pages <= 1000:
        raise InvalidRepoUrlError("expected --per-page 1..100 and --max-pages 1..1000")
    api = GithubAPI(token="")
    records = {}
    names = set()
    reason = None
    pages = 0
    status = "ok"
    for page in range(1, max_pages + 1):
        try:
            batch = api.get_org_repos(org, page, per_page)
            if not isinstance(batch, list) or len(batch) > per_page:
                raise ValueError("invalid_page")
            checked = [_public_repo(row, org) for row in batch]
            more = _more_pages(api.last_link, page)
            # If a proxy dropped Link, a full page alone does not prove completion.
            if not api.last_link and len(batch) == per_page:
                more = True
            if more and not checked:
                raise ValueError("empty_intermediate_page")
        except GithubAPIError as exc:
            status, reason = failure(exc)
            break
        except ValueError as exc:
            status, reason = "unavailable", str(exc)
            break
        pages += 1
        for row in checked:
            name = row["full_name"].lower()
            if row["id"] in records or name in names:
                reason = "unstable_pagination"
                continue
            records[row["id"]] = row
            names.add(name)
        if reason or not more:
            break
    else:
        reason = "page_limit"
    if reason and pages:
        status = "partial"
    return {
        "scope": "organization",
        "organization": org,
        "status": status,
        "complete": status == "ok",
        "reason": reason,
        "pages": pages,
        "per_page": per_page,
        "count": len(records),
        "repositories": list(records.values()),
    }
