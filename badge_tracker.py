"""Read GitHub profile achievements, memberships and contribution counts."""

import argparse
import json
import re
import subprocess
import sys
from html.parser import HTMLParser
from urllib.error import URLError
from urllib.request import Request, urlopen


QUERY = """
query Report($includeAll: Boolean!) {
  viewer {
    login
    isDeveloperProgramMember
    isCampusExpert
    isGitHubStar
    repositoryDiscussionComments(first: 1, onlyAnswers: true) { totalCount }
    repositories(first: 1, ownerAffiliations: OWNER, privacy: PUBLIC, isFork: false,
                 orderBy: {field: STARGAZERS, direction: DESC}) {
      nodes { url stargazerCount }
    }
  }
  public: search(type: ISSUE, query: "author:@me is:pr is:merged is:public") {
    issueCount
  }
  merged: search(type: ISSUE, query: "author:@me is:pr is:merged")
          @include(if: $includeAll) { issueCount }
}
"""

PROGRAMS = {
    "isDeveloperProgramMember": "Developer Program",
    "isCampusExpert": "Campus Expert",
    "isGitHubStar": "GitHub Stars",
}


class Profile(HTMLParser):
    """Extract public cards once, ignoring the sidebar's duplicate icons."""

    def __init__(self):
        super().__init__()
        self.cards = []
        self.pro_visible = False
        self.developer_highlight = False

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if attributes.get("title") == "Label: Pro":
            self.pro_visible = True
        if tag == "a" and (attributes.get("href") or "").rstrip("/").endswith("/github-developer-program"):
            self.developer_highlight = True
        classes = (attributes.get("class") or "").split()
        if tag != "img" or "achievement-badge-card" not in classes:
            return
        name = (attributes.get("alt") or "").removeprefix("Achievement: ").strip()
        asset = attributes.get("src") or ""
        tier = re.search(r"-(default|bronze|silver|gold)-", asset)
        if name and not any(card["name"] == name for card in self.cards):
            self.cards.append({"name": name, "tier": tier[1] if tier else None})


def profile_data(url):
    profile = Profile()
    request = Request(url, headers={"Accept": "text/html", "User-Agent": "BadgeTracker/1"})
    try:
        with urlopen(request, timeout=15) as response:
            profile.feed(response.read().decode("utf-8"))
            profile.close()
    except (URLError, OSError, UnicodeError):
        return {
            "status": "unavailable", "cards": None,
            "pro_visible": None, "developer_highlight": None,
        }
    return {
        "status": "ok" if profile.cards else "no_cards_detected",
        "cards": profile.cards,
        "pro_visible": profile.pro_visible,
        "developer_highlight": profile.developer_highlight,
    }


def api_data(include_all):
    result = subprocess.run(
        ["gh", "api", "--hostname", "github.com", "graphql", "-f", f"query={QUERY}",
         "-F", f"includeAll={str(include_all).lower()}"],
        capture_output=True, text=True, timeout=30, check=True,
    )
    payload = json.loads(result.stdout)
    if payload.get("errors") or not payload.get("data"):
        raise ValueError("Incomplete GraphQL response")
    return payload["data"]


def build_report(include_all=False, api_only=False):
    data = api_data(include_all)
    user = data["viewer"]
    url = f"https://github.com/{user['login']}?tab=achievements"
    repos = user["repositories"]["nodes"]
    report = {
        "login": user["login"],
        "profile_url": url,
        "profile": None if api_only else profile_data(url),
        "memberships": {name: user.get(field) for field, name in PROGRAMS.items()},
        "public_merged_prs": data["public"]["issueCount"],
        "accepted_repository_answers": user["repositoryDiscussionComments"]["totalCount"],
        "top_public_nonfork": repos[0] if repos else None,
    }
    if include_all:
        report["all_visible_merged_prs"] = data["merged"]["issueCount"]
    return report


def describe(report):
    yield report["profile_url"]
    profile = report["profile"]
    if profile is not None:
        yield "\nPublic profile"
        if profile["status"] == "unavailable":
            yield "  Profile unavailable. Activity counts are still available."
        elif not profile["cards"]:
            yield "  No cards detected. Check profile visibility or page markup."
        for card in profile["cards"] or []:
            tier = card["tier"]
            label = "" if tier in (None, "default") else f" ({tier})"
            yield f"  {card['name']}{label}"
        if profile["developer_highlight"]:
            yield "  Developer Program Member highlight"
        if profile["pro_visible"]:
            yield "  GitHub Pro highlight"

    yield "\nProgram membership"
    for name, member in report["memberships"].items():
        status = {True: "yes", False: "no", None: "unknown"}[member]
        yield f"  {name} — {status}"

    yield "\nActivity"
    yield f"  Public merged pull requests — {report['public_merged_prs']}"
    if "all_visible_merged_prs" in report:
        yield f"  All visible merged pull requests — {report['all_visible_merged_prs']}"
    yield f"  Accepted repository answers — {report['accepted_repository_answers']}"
    repo = report["top_public_nonfork"]
    if repo:
        yield f"  Top public non-fork — {repo['url']} ({repo['stargazerCount']} stars)"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="Print machine-readable JSON")
    parser.add_argument("--api-only", action="store_true", help="Skip the public profile page")
    parser.add_argument("--include-all", action="store_true",
                        help="Add the merged PR total including accessible non-public work")
    args = parser.parse_args()
    try:
        report = build_report(args.include_all, args.api_only)
    except FileNotFoundError:
        sys.exit("Install the GitHub CLI (gh) and sign in to github.com.")
    except (subprocess.SubprocessError, OSError, KeyError, TypeError, ValueError) as exc:
        sys.exit(f"GitHub query failed ({type(exc).__name__}). Check gh auth status and connectivity.")
    print(json.dumps(report, indent=2) if args.json else "\n".join(describe(report)))


if __name__ == "__main__":
    main()
