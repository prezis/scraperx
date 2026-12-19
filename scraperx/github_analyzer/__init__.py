"""scraperx.github_analyzer — deep repo trust analysis.

Public API:
    from scraperx.github_analyzer import analyze_repo, GithubAnalyzer
    from scraperx.github_analyzer import GithubReport, ExternalMention

    from scraperx.github_analyzer import read_file, list_org_repos
"""

from scraperx.github_analyzer.core import (
    GithubAnalyzer,
    InvalidRepoUrlError,
    RepoRef,
    analyze_repo,
    parse_repo_url,
)
from scraperx.github_analyzer.readers import list_org_repos, read_file
from scraperx.github_analyzer.schemas import (
    ContributorInfo,
    ExternalMention,
    ForkInfo,
    GithubReport,
    RepoTrustScore,
    SecurityAdvisory,
    TrendingRepo,
)

__all__ = [
    "ContributorInfo",
    "ExternalMention",
    "ForkInfo",
    "GithubAnalyzer",
    "GithubReport",
    "InvalidRepoUrlError",
    "RepoRef",
    "RepoTrustScore",
    "SecurityAdvisory",
    "TrendingRepo",
    "analyze_repo",
    "list_org_repos",
    "parse_repo_url",
    "read_file",
]
