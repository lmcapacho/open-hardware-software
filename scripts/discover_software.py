#!/usr/bin/env python3
"""Find maintained, end-user circuit-simulation applications for the catalog."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import time
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


SEARCH_TOPICS = ("circuit-simulation", "eda")
SEARCH_TERMS = ("circuit simulator", "rf simulator", "electromagnetic simulator")
SIMULATION_TERMS = ("simulator", "simulation")
EXCLUDED_TERMS = (
    "agent",
    "board",
    "bom",
    "component library",
    "compact model",
    "core",
    "firmware",
    "hardware description language",
    "mcp",
    "model-context-protocol",
    "plugin",
    "roadmap",
    "skill",
    "tutorial",
    "verilog-a",
)
MINIMUM_STARS = 10
MAXIMUM_CANDIDATES = 20
ACTIVE_WITHIN_DAYS = 540
USER_AGENT = "open-hardware-software-discovery/1.0"
CODEBERG_RETRIES = 2
CODEBERG_SEARCH_DELAY_SECONDS = 2
CODEBERG_DEFAULT_RETRY_AFTER_SECONDS = 60


class CodebergRateLimitError(RuntimeError):
    """Raised when Codeberg keeps rejecting a request after the retry budget."""


def retry_after_seconds(error: HTTPError) -> int:
    value = error.headers.get("Retry-After")
    if value:
        try:
            return max(1, int(value))
        except ValueError:
            try:
                retry_at = parsedate_to_datetime(value)
                return max(1, int((retry_at - dt.datetime.now(retry_at.tzinfo)).total_seconds()))
            except (TypeError, ValueError):
                pass
    return CODEBERG_DEFAULT_RETRY_AFTER_SECONDS


def github_request(url: str, token: str | None) -> dict:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": USER_AGENT,
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    with urlopen(Request(url, headers=headers), timeout=30) as response:
        return json.load(response)


def catalog_repositories(catalog: list[dict]) -> set[str]:
    repositories = set()
    for tool in catalog:
        url = tool.get("repository_url", "").rstrip("/")
        if url:
            repositories.add(url.lower())
    return repositories


def search_topic(topic: str, token: str | None) -> list[dict]:
    query = f"topic:{topic} archived:false fork:false stars:>={MINIMUM_STARS}"
    url = "https://api.github.com/search/repositories?" + urlencode(
        {"q": query, "sort": "updated", "order": "desc", "per_page": 20}
    )
    response = github_request(url, token)
    return response.get("items", [])


def search_gitlab(term: str) -> list[dict]:
    url = "https://gitlab.com/api/v4/projects?" + urlencode(
        {"search": term, "simple": "true", "order_by": "last_activity_at", "sort": "desc", "per_page": 20}
    )
    with urlopen(Request(url, headers={"User-Agent": USER_AGENT}), timeout=30) as response:
        return json.load(response)


def codeberg_request(url: str) -> dict:
    for attempt in range(CODEBERG_RETRIES + 1):
        try:
            with urlopen(Request(url, headers={"User-Agent": USER_AGENT}), timeout=30) as response:
                return json.load(response)
        except HTTPError as error:
            if error.code != 429:
                raise
            if attempt == CODEBERG_RETRIES:
                raise CodebergRateLimitError("HTTP 429: rate limit remained in effect after retries") from error
            time.sleep(retry_after_seconds(error))
    raise AssertionError("Codeberg retry loop exited unexpectedly")


def search_codeberg(term: str) -> list[dict]:
    url = "https://codeberg.org/api/v1/repos/search?" + urlencode({"q": term, "limit": 20})
    return codeberg_request(url).get("data", [])


def is_active(repository: dict, cutoff: dt.datetime) -> bool:
    pushed_at = repository.get("pushed_at")
    license_info = repository.get("license") or {}
    license_id = license_info.get("spdx_id")
    if not pushed_at or not license_id or license_id == "NOASSERTION":
        return False
    pushed_date = dt.datetime.fromisoformat(pushed_at.replace("Z", "+00:00"))
    return pushed_date >= cutoff


def is_relevant(repository: dict) -> bool:
    text = " ".join([repository.get("full_name", ""), repository.get("description") or ""]).casefold()
    return any(term in text for term in SIMULATION_TERMS) and not any(term in text for term in EXCLUDED_TERMS)


def latest_stable_release(repository: str, token: str | None) -> dict | None:
    try:
        release = github_request(f"https://api.github.com/repos/{repository}/releases/latest", token)
    except Exception:
        return None
    if release.get("prerelease") or not release.get("published_at"):
        return None
    return release


def gitlab_latest_release(project_id: int) -> dict | None:
    url = f"https://gitlab.com/api/v4/projects/{project_id}/releases/permalink/latest"
    try:
        with urlopen(Request(url, headers={"User-Agent": USER_AGENT}), timeout=30) as response:
            release = json.load(response)
    except Exception:
        return None
    if release.get("upcoming_release") or not release.get("released_at"):
        return None
    return {"tag_name": release["tag_name"], "published_at": release["released_at"]}


def codeberg_project(full_name: str) -> dict | None:
    url = f"https://codeberg.org/api/v1/repos/{full_name}"
    try:
        return codeberg_request(url)
    except Exception:
        return None


def codeberg_latest_release(full_name: str) -> dict | None:
    url = f"https://codeberg.org/api/v1/repos/{full_name}/releases/latest"
    try:
        release = codeberg_request(url)
    except Exception:
        return None
    if release.get("prerelease") or not release.get("published_at"):
        return None
    return {"tag_name": release["tag_name"], "published_at": release["published_at"]}


def add_candidate(candidates: dict[str, dict], repository: dict, release: dict, source: str, topic: str) -> None:
    url = repository["html_url"].rstrip("/")
    candidate = candidates.setdefault(
        url.lower(),
        {
            "name": repository["full_name"],
            "url": url,
            "description": repository.get("description") or "No description provided.",
            "license": repository["license"]["spdx_id"],
            "stars": repository["stargazers_count"],
            "pushed_at": repository["pushed_at"][:10],
            "version": release["tag_name"],
            "release_date": release["published_at"][:10],
            "sources": set(),
            "topics": set(),
        },
    )
    candidate["sources"].add(source)
    candidate["topics"].add(topic)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, default=Path("index.json"))
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()

    catalog = json.loads(args.catalog.read_text(encoding="utf-8"))
    existing = catalog_repositories(catalog)
    token = os.environ.get("GITHUB_TOKEN")
    cutoff = dt.datetime.now(dt.UTC) - dt.timedelta(days=ACTIVE_WITHIN_DAYS)
    candidates: dict[str, dict] = {}
    errors = []
    warnings = []

    for topic in SEARCH_TOPICS:
        try:
            repositories = search_topic(topic, token)
        except Exception as error:  # The report should preserve failures instead of aborting the workflow.
            errors.append({"topic": topic, "message": str(error)})
            continue
        for repository in repositories:
            html_url = repository["html_url"].rstrip("/")
            if html_url.lower() in existing or not is_active(repository, cutoff) or not is_relevant(repository):
                continue
            release = latest_stable_release(repository["full_name"], token)
            if release is None or release["published_at"][:10] < cutoff.date().isoformat():
                continue
            add_candidate(candidates, repository, release, "GitHub", topic)

    for term in SEARCH_TERMS:
        try:
            projects = search_gitlab(term)
        except Exception as error:
            errors.append({"source": "GitLab", "topic": term, "message": str(error)})
            continue
        for project in projects:
            license_info = project.get("license") or {}
            repository = {
                "full_name": project["path_with_namespace"],
                "html_url": project["web_url"],
                "description": project.get("description"),
                "license": {"spdx_id": license_info.get("key", "NOASSERTION")},
                "stargazers_count": project.get("star_count", 0),
                "pushed_at": project.get("last_activity_at"),
            }
            if (
                repository["html_url"].lower() in existing
                or repository["stargazers_count"] < MINIMUM_STARS
                or not is_active(repository, cutoff)
                or not is_relevant(repository)
            ):
                continue
            release = gitlab_latest_release(project["id"])
            if release is None or release["published_at"][:10] < cutoff.date().isoformat():
                continue
            add_candidate(candidates, repository, release, "GitLab", term)

    for term_index, term in enumerate(SEARCH_TERMS):
        if term_index:
            time.sleep(CODEBERG_SEARCH_DELAY_SECONDS)
        try:
            results = search_codeberg(term)
        except CodebergRateLimitError as error:
            warnings.append({"source": "Codeberg", "topic": "remaining queries", "message": str(error)})
            break
        except Exception as error:
            errors.append({"source": "Codeberg", "topic": term, "message": str(error)})
            continue
        for result in results:
            if result.get("stars_count", 0) < MINIMUM_STARS:
                continue
            project = codeberg_project(result["full_name"])
            if project is None:
                continue
            license_info = project.get("license") or {}
            repository = {
                "full_name": project["full_name"],
                "html_url": project["html_url"],
                "description": project.get("description"),
                "license": {"spdx_id": license_info.get("key", "NOASSERTION")},
                "stargazers_count": project.get("stars_count", 0),
                "pushed_at": project.get("updated_at"),
            }
            if (
                repository["html_url"].lower() in existing
                or not is_active(repository, cutoff)
                or not is_relevant(repository)
            ):
                continue
            release = codeberg_latest_release(project["full_name"])
            if release is None or release["published_at"][:10] < cutoff.date().isoformat():
                continue
            add_candidate(candidates, repository, release, "Codeberg", term)

    ranked_candidates = sorted(candidates.values(), key=lambda item: (-item["stars"], item["name"].casefold()))
    for candidate in ranked_candidates:
        candidate["sources"] = sorted(candidate["sources"])
        candidate["topics"] = sorted(candidate["topics"])

    report = {
        "tool_count": len(catalog),
        "minimum_stars": MINIMUM_STARS,
        "active_within_days": ACTIVE_WITHIN_DAYS,
        "candidates": ranked_candidates[:MAXIMUM_CANDIDATES],
        "errors": errors,
        "warnings": warnings,
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"Found {len(report['candidates'])} candidate(s) from {len(SEARCH_TOPICS)} topics and {len(SEARCH_TERMS)} cross-forge searches.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
