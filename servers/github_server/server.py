
import base64
import json
import os
import re
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

from dotenv import load_dotenv
from mcp.server import MCPServer


PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env", override=True)

GITHUB_TOKEN = os.getenv("GITHUB_TOKEN")

mcp = MCPServer("GitHub MCP Server")
API_BASE = "https://api.github.com"


def validate_repository(owner: str, repo: str):
    """Validate GitHub owner and repository names."""

    pattern = re.compile(r"^[A-Za-z0-9_.-]+$")

    if not owner or not pattern.fullmatch(owner):
        raise ValueError("Invalid GitHub owner name.")

    if not repo or not pattern.fullmatch(repo):
        raise ValueError("Invalid GitHub repository name.")


def github_request(endpoint: str, method: str = "GET", data=None):
    """Send an authenticated request to GitHub."""

    if not GITHUB_TOKEN:
        raise RuntimeError("GITHUB_TOKEN is missing from .env.")

    request = Request(
        f"{API_BASE}{endpoint}",
        data=json.dumps(data).encode("utf-8") if data is not None else None,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {GITHUB_TOKEN}",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "MCP-Hub-GitHub-Server"
        },
        method=method
    )

    try:
        with urlopen(request, timeout=20) as response:
            content = response.read().decode("utf-8")
            return json.loads(content) if content else {}

    except HTTPError as error:
        if error.code == 401:
            raise RuntimeError("GitHub authentication failed. Check your token.")
        if error.code == 403:
            raise RuntimeError("GitHub access denied. Check token permissions.")
        if error.code == 404:
            raise RuntimeError("Repository or resource not found.")
        raise RuntimeError(f"GitHub API error: {error.code}")

    except URLError as error:
        raise RuntimeError(f"GitHub connection failed: {error.reason}")


@mcp.tool()
def get_repository(owner: str, repo: str) -> str:
    """Get GitHub repository information."""

    validate_repository(owner, repo)

    result = github_request(
        f"/repos/{quote(owner, safe='')}/{quote(repo, safe='')}"
    )

    return json.dumps({
        "name": result.get("name"),
        "full_name": result.get("full_name"),
        "description": result.get("description"),
        "private": result.get("private"),
        "default_branch": result.get("default_branch"),
        "html_url": result.get("html_url"),
        "stars": result.get("stargazers_count"),
        "open_issues": result.get("open_issues_count")
    }, indent=2)


@mcp.tool()
def list_issues(
    owner: str,
    repo: str,
    state: str = "open",
    per_page: int = 10
) -> str:
    """List GitHub repository issues."""

    validate_repository(owner, repo)

    if state not in {"open", "closed", "all"}:
        raise ValueError("State must be open, closed, or all.")

    if not 1 <= per_page <= 50:
        raise ValueError("per_page must be between 1 and 50.")

    result = github_request(
        f"/repos/{quote(owner, safe='')}/{quote(repo, safe='')}"
        f"/issues?state={state}&per_page={per_page}"
    )

    issues = [
        {
            "number": item.get("number"),
            "title": item.get("title"),
            "state": item.get("state"),
            "html_url": item.get("html_url")
        }
        for item in result
        if "pull_request" not in item
    ]

    return json.dumps(issues, indent=2)


@mcp.tool()
def list_branches(
    owner: str,
    repo: str,
    per_page: int = 20
) -> str:
    """List GitHub repository branches."""

    validate_repository(owner, repo)

    if not 1 <= per_page <= 50:
        raise ValueError("per_page must be between 1 and 50.")

    result = github_request(
        f"/repos/{quote(owner, safe='')}/{quote(repo, safe='')}"
        f"/branches?per_page={per_page}"
    )

    branches = [
        {
            "name": branch.get("name"),
            "protected": branch.get("protected")
        }
        for branch in result
    ]

    return json.dumps(branches, indent=2)


@mcp.tool()
def read_file(
    owner: str,
    repo: str,
    path: str,
    ref: str = ""
) -> str:
    """Read a text file from a GitHub repository."""

    validate_repository(owner, repo)

    if not path or path.startswith("/") or ".." in Path(path).parts:
        raise ValueError("Invalid repository file path.")

    endpoint = (
        f"/repos/{quote(owner, safe='')}/{quote(repo, safe='')}"
        f"/contents/{quote(path, safe='/')}"
    )

    if ref:
        endpoint += f"?ref={quote(ref, safe='')}"

    result = github_request(endpoint)

    if result.get("type") != "file":
        raise ValueError("Requested path is not a file.")

    if result.get("encoding") != "base64":
        raise ValueError("Unsupported GitHub file encoding.")

    content = base64.b64decode(result.get("content", ""))
    return content.decode("utf-8", errors="replace")[:20000]


@mcp.tool()
def create_issue(
    owner: str,
    repo: str,
    title: str,
    body: str = ""
) -> str:
    """Create an issue in a GitHub repository."""

    validate_repository(owner, repo)

    if not title or not title.strip():
        raise ValueError("Issue title cannot be empty.")

    if len(title) > 200 or len(body) > 10000:
        raise ValueError("Issue title or body is too long.")

    result = github_request(
        f"/repos/{quote(owner, safe='')}/{quote(repo, safe='')}/issues",
        method="POST",
        data={"title": title.strip(), "body": body}
    )

    return json.dumps({
        "message": "Issue created successfully.",
        "number": result.get("number"),
        "title": result.get("title"),
        "html_url": result.get("html_url")
    }, indent=2)


if __name__ == "__main__":
    mcp.run()
