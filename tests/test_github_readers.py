"""GitHub CLI regression tests. All responses are local, including error paths."""

from __future__ import annotations

import base64
import hashlib
import io
import json
import sqlite3
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit

import pytest

from scraperx.github_analyzer import (
    GithubAnalyzer,
    InvalidRepoUrlError,
    list_org_repos,
    parse_repo_url,
    read_file,
)
from scraperx.github_analyzer.cli import main_github, render_markdown
from scraperx.github_analyzer.github_api import GithubAPI, GithubAPIError, RateLimitExceededError, RepoNotFoundError
from scraperx.github_analyzer.schemas import GithubReport
from scraperx.github_analyzer.synthesis import synthesize
from scraperx.github_analyzer.telemetry import log_verdict, prompt_and_log_verdict

LINK = "https://github.com/example/project/blob/main/src/file.py"
COMMIT = "a" * 40
CONTENT = "first\r\nsecond\n\nlast π".encode()


def _file(data=CONTENT, **overrides):
    digest = hashlib.sha1(f"blob {len(data)}\0".encode() + data, usedforsecurity=False).hexdigest()
    return {
        "type": "file",
        "path": "src/file.py",
        "sha": digest,
        "size": len(data),
        "encoding": "base64",
        "content": base64.encodebytes(data).decode(),
        **overrides,
    }


def _repo(i, **overrides):
    return {"id": i, "full_name": f"Example/repo-{i}", "private": False, "visibility": "public", **overrides}


def _page(n, rel="next"):
    return f'<https://api.github.com/organizations/42/repos?page={n}&per_page=2>; rel="{rel}"'


def _response(body, link=""):
    resp = MagicMock()
    resp.__enter__.return_value = resp
    resp.read.return_value = json.dumps(body).encode()
    resp.headers = {"Link": link}
    return resp


@pytest.fixture(autouse=True)
def no_external_dependencies(monkeypatch):
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)

    def unexpected(*args, **kwargs):
        pytest.fail("unexpected external request or local side effect")

    monkeypatch.setattr("urllib.request.urlopen", unexpected)
    monkeypatch.setattr("urllib.request.build_opener", unexpected)
    monkeypatch.setattr("scraperx.github_analyzer.cli.SocialDB", unexpected)
    monkeypatch.setattr("scraperx.github_analyzer.cli._try_get_local_llm_fn", lambda: None)
    monkeypatch.setattr("scraperx.github_analyzer.cli._try_get_web_search_fn", lambda: None)


@pytest.fixture
def public():
    with patch("urllib.request.build_opener") as build:
        yield build.return_value.open


@pytest.mark.parametrize(
    ("error", "status", "reason", "code"),
    [
        (RepoNotFoundError("404"), "not_found", "not_found_or_inaccessible", 1),
        (RateLimitExceededError(123), "unavailable", "rate_limited", 3),
        (GithubAPIError("sensitive upstream message"), "unavailable", "request_failed", 3),
    ],
)
def test_no_score_or_verdict_for_failed_metadata(error, status, reason, code, capsys):
    with (
        patch.object(GithubAPI, "get_repo", side_effect=error),
        patch.object(GithubAPI, "get_contributors") as rest,
        patch("scraperx.github_analyzer.cli.prompt_and_log_verdict") as log,
    ):
        assert main_github(["github", "example/project", "--no-cache", "--json", "--log-verdict"]) == code
        out = capsys.readouterr().out
        payload = json.loads(out)
        assert "sensitive upstream" not in out
        assert payload["trust"] is None and payload["status"] == status and payload["reason"] == reason
        report = GithubAnalyzer().analyze_repo("example/project")
        assert "/100" not in render_markdown(report)
        assert synthesize(report, local_llm_fn=lambda **kw: pytest.fail("LLM")).trust is None
        assert not log_verdict(report)
        prompt_and_log_verdict(report, _input_fn=lambda: pytest.fail("prompt"))
        rest.assert_not_called()
        log.assert_not_called()


@pytest.mark.parametrize("payload", [{}, [], {"id": 1, "full_name": "example/project", "stargazers_count": "bad"}])
def test_invalid_core_response_never_scores(payload):
    with patch.object(GithubAPI, "get_repo", return_value=payload):
        report = GithubAnalyzer().analyze_repo("example/project")
    assert report.trust is None and report.status == "unavailable"


@pytest.mark.parametrize(
    "error",
    [TimeoutError(), HTTPError("url", 429, "", {}, None), HTTPError("url", 403, "", {"Retry-After": "4"}, None)],
)
def test_transport_failure_returns_machine_status(error):
    with patch("urllib.request.urlopen", side_effect=error):
        report = GithubAnalyzer().analyze_repo("example/project")
    assert report.status == "unavailable" and report.trust is None
    if isinstance(error, HTTPError):
        assert report.reason == "rate_limited"


def test_real_zero_is_separate_from_missing(capsys):
    report = GithubReport("example", "project", "https://github.com/example/project")
    with patch("scraperx.github_analyzer.cli.GithubAnalyzer") as analyzer:
        analyzer.return_value.analyze_repo.return_value = report
        assert main_github(["github", "example/project", "--json", "--no-mentions"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["status"] == "ok" and out["trust"]["overall"] == 0


def test_repo_scope_retains_target_and_optional_readme_404_is_nonfatal():
    with patch("scraperx.github_analyzer.core.GithubAPI") as api:
        client = api.return_value
        client.get_repo.return_value = {
            "id": 1,
            "full_name": "example/project",
            "stargazers_count": 0,
            "forks_count": 0,
            "open_issues_count": 0,
        }
        for method in (client.get_contributors, client.get_top_forks, client.get_recent_commits, client.get_advisories):
            method.return_value = []
        client.get_readme.side_effect = RepoNotFoundError("404")
        report = GithubAnalyzer().analyze_repo(LINK + "?ignored=private#L2", skip_mentions=True)
    assert report.status == "ok" and report.trust is not None and report.scope == "repository"
    assert (report.requested_ref, report.requested_path) == ("main", "src/file.py")
    assert report.requested_target == "blob/main/src/file.py"
    assert "--file" in render_markdown(report)
    assert "private" not in json.dumps(report.to_dict())
    assert "README not found" in report.warnings
    client.get_file.assert_not_called()


@pytest.mark.parametrize(
    "spec",
    [
        "invalid",
        "https://github.com.invalid/example/project",
        "https://github.com@invalid.example/example/project",
        "git@other:example/project",
        "example/project/blob/main/%2e%2e/test",
        "https://[oops/example/project",
    ],
)
def test_reject_invalid_input_before_opening_database(spec, capsys):
    assert main_github(["github", spec, "--json"]) == 2
    assert json.loads(capsys.readouterr().out)["status"] == "invalid"


@pytest.mark.parametrize("error", [PermissionError(), sqlite3.OperationalError("read only")])
def test_cache_unavailable_is_optional(error, capsys):
    with (
        patch("scraperx.github_analyzer.cli.SocialDB", side_effect=error),
        patch("scraperx.github_analyzer.cli.GithubAnalyzer") as analyzer,
    ):
        analyzer.return_value.analyze_repo.return_value = GithubReport("example", "project", "example")
        assert main_github(["github", "example/project", "--json"]) == 0
        assert analyzer.call_args.kwargs["db"] is None
    assert json.loads(capsys.readouterr().out)["status"] == "ok"


def test_file_is_pinned_numbered_and_anonymous(public, monkeypatch, capsys):
    monkeypatch.setenv("GITHUB_TOKEN", "ignored-test-value")
    public.side_effect = [_response({"sha": COMMIT}), _response(_file())]
    assert main_github(["github", "--file", LINK + "#L2-L4", "--json"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["scope"] == "file" and "trust" not in result
    assert result["url"] == LINK.replace("main", COMMIT)
    assert result["commit_sha"] == COMMIT and result["blob_sha"] == _file()["sha"]
    assert result["lines"] == [
        {"number": 2, "text": "second"},
        {"number": 3, "text": ""},
        {"number": 4, "text": "last π"},
    ]
    req1, req2 = [c.args[0] for c in public.call_args_list]
    assert req1.full_url.startswith("https://api.github.com/repos/example/project/commits/main?")
    assert req2.full_url == f"https://api.github.com/repos/example/project/contents/src/file.py?ref={COMMIT}"
    for req in (req1, req2):
        assert not req.has_header("Authorization")


@pytest.mark.parametrize("encoded", [True, False])
def test_slash_branch_and_encoded_path(public, encoded):
    branch = "feature%2Fwork" if encoded else "feature/work"
    link = LINK.replace("main", branch).replace("file.py", "a%20b%23c.txt")
    public.side_effect = [_response({"sha": COMMIT}), _response(_file(path="src/a b#c.txt"))]
    result = read_file(link, ref="" if encoded else "feature/work", lines="1")
    assert result["lines"] == [{"number": 1, "text": "first"}]
    assert result["ref"] == "feature/work" and result["path"] == "src/a b#c.txt"
    req1, req2 = [c.args[0].full_url for c in public.call_args_list]
    assert "/commits/feature%2Fwork?" in req1 and "/src/a%20b%23c.txt?" in req2


def test_requested_branch_must_agree_with_url():
    with pytest.raises(InvalidRepoUrlError):
        read_file(LINK, ref="other")
    assert parse_repo_url(LINK.replace("main", "dev/test"), explicit_ref="dev/test").path == "src/file.py"


@pytest.mark.parametrize(
    "bad",
    [
        _file(sha="b" * 40),
        _file(size=1),
        _file(path="other"),
        _file(type="symlink"),
        _file(encoding="none"),
        _file(content="bad!"),
        _file(data=b"abc\0def"),
        _file(data=b"\xff"),
        _file(size=1048577),
        _file(submodule_git_url="remote"),
        [],
    ],
)
def test_invalid_or_unsupported_file_is_not_returned(public, bad):
    public.side_effect = [_response({"sha": COMMIT}), _response(bad)]
    result = read_file(LINK)
    assert result["status"] == "unavailable" and result["lines"] == [] and "blob_sha" not in result


def test_commit_mismatch_prevents_file_read(public):
    public.return_value = _response({"sha": "b" * 40})
    assert read_file(LINK.replace("main", COMMIT))["reason"] == "commit_mismatch"
    assert public.call_count == 1


@pytest.mark.parametrize("lines", ["3-1", "0", "-1", "99-end"])
def test_bad_range_before_request(lines):
    with pytest.raises(InvalidRepoUrlError):
        read_file(LINK, lines=lines)


def test_no_silent_range_clipping(public):
    public.side_effect = [_response({"sha": COMMIT}), _response(_file())]
    assert read_file(LINK, lines="1-8")["status"] == "invalid_range"


@pytest.mark.parametrize("stage", ["file", "ref"])
def test_missing_file_or_ref_is_identifiable(public, stage):
    public.side_effect = ([_response({"sha": COMMIT})] if stage == "file" else []) + [
        HTTPError("url", 404, "", {}, None)
    ]
    out = read_file(LINK)
    assert out["status"] == "not_found" and out["stage"] == stage and not out["lines"]


def test_org_public_only_and_paginated(public, capsys, monkeypatch):
    monkeypatch.setenv("GITHUB_TOKEN", "unused")
    public.side_effect = [_response([_repo(1), _repo(2)], _page(2)), _response([_repo(3)], _page(1, "prev"))]
    assert main_github(["github", "--org", "example", "--per-page", "2", "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["complete"] and out["pages"] == 2 and out["count"] == 3
    assert [r["id"] for r in out["repositories"]] == [1, 2, 3]
    for n, call in enumerate(public.call_args_list, 1):
        req = call.args[0]
        assert not req.has_header("Authorization")
        parsed = urlsplit(req.full_url)
        assert parsed.netloc == "api.github.com" and parsed.path == "/orgs/example/repos"
        assert parse_qs(parsed.query) == {
            "page": [str(n)],
            "per_page": ["2"],
            "sort": ["full_name"],
            "direction": ["asc"],
            "type": ["public"],
        }


def test_empty_organization(public):
    public.return_value = _response([])
    out = list_org_repos("example")
    assert out["complete"] and out["count"] == 0 and out["pages"] == 1


def test_page_limit_keeps_partial_result(public, capsys):
    public.return_value = _response([_repo(1)], _page(2))
    assert main_github(["github", "--org", "example", "--max-pages", "1", "--json"]) == 3
    result = json.loads(capsys.readouterr().out)
    assert result["status"] == "partial" and result["reason"] == "page_limit" and not result["complete"]
    assert public.call_count == 1 and result["count"] == 1


@pytest.mark.parametrize(
    "bad",
    [
        _response([_repo(1), _repo(3)]),
        _response([_repo(3, private=True)]),
        _response([_repo(3, full_name="other/project")]),
        _response([], _page(3)),
        _response([_repo(3)], _page(7)),
        _response([_repo(3)], _page(3).replace("api.github.com", "example.invalid")),
        HTTPError("url", 429, "", {}, io.BytesIO()),
        TimeoutError(),
        HTTPError("url", 404, "", {}, None),
    ],
)
def test_failed_second_page_remains_partial_without_duplicates(public, bad):
    public.side_effect = [_response([_repo(1), _repo(2)], _page(2)), bad]
    result = list_org_repos("example", per_page=2)
    rows = result["repositories"]
    assert not result["complete"] and result["status"] == "partial" and result["reason"]
    assert [row["id"] for row in rows][:2] == [1, 2]
    assert len({row["id"] for row in rows}) == len(rows)
    assert all(row["full_name"].startswith("Example/") for row in rows)
    assert public.call_count == 2


@pytest.mark.parametrize(
    "args", [["example/project"], ["../org"], ["example", "--max-pages", "0"], ["example", "--per-page", "101"]]
)
def test_invalid_organization_or_paging_parameters(args, capsys):
    assert main_github(["github", "--org", *args, "--json"]) == 2
    assert json.loads(capsys.readouterr().out)["status"] == "invalid"


def test_repository_identity_mismatch_does_not_score():
    response = _response({"id": 2, "full_name": "other/project"})
    with patch("urllib.request.urlopen", return_value=response), pytest.raises(GithubAPIError, match="identity"):
        GithubAPI().get_repo("example", "project")


def test_missing_link_on_full_page_requires_confirmation(public):
    public.side_effect = [_response([_repo(1)]), _response([_repo(2)]), _response([])]
    out = list_org_repos("example", per_page=1)
    assert out["complete"] and out["pages"] == 3 and out["count"] == 2


def test_file_human_output_and_line_number(public, capsys):
    public.side_effect = [_response({"sha": COMMIT}), _response(_file())]
    assert main_github(["github", LINK, "--file", "--lines", "2"]) == 0
    out = capsys.readouterr().out
    assert COMMIT in out and "2  second" in out and "first" not in out


def test_file_redirect_does_not_load_content(public):
    public.side_effect = HTTPError("url", 302, "Moved", {"Location": "https://example.org/"}, None)
    result = read_file(LINK)
    assert result["reason"] == "http_302" and result["status"] == "unavailable"
    assert public.call_count == 1


def test_missing_org_and_authentication_are_distinct(public):
    public.side_effect = [HTTPError("url", n, "", {}, None) for n in (404, 403)]
    for status in ("not_found", "unavailable"):
        result = list_org_repos("example")
        assert result["status"] == status and not result["complete"] and result["pages"] == 0
