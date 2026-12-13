# Badge Tracker

Check which achievements appear on your public GitHub profile and compare them with the activity GitHub reports for your account. The command runs locally and makes read-only requests.

## Quick start

Use Python 3.9 or newer and the [GitHub CLI](https://cli.github.com/). Sign in with `gh auth login` if needed, then run this command from the project directory.

```sh
python3 badge_tracker.py
```

The report lists public achievement cards and their visible tiers, GitHub Pro and Developer Program highlights, program memberships, public merged pull requests, accepted repository Discussion answers and the most-starred public repository you own that isn’t a fork.

## Options

| Command | Result |
| --- | --- |
| `python3 badge_tracker.py --json` | Print a JSON report for another tool. |
| `python3 badge_tracker.py --api-only` | Skip the public profile page. The JSON profile field is null. |
| `python3 badge_tracker.py --include-all` | Also report the total merged pull requests visible to the signed-in account, including non-public work. |

The flags work together. To check program memberships without requesting the profile page, run `python3 badge_tracker.py --api-only --json`.

## How to read the report

The [GitHub GraphQL API](https://docs.github.com/en/graphql) supplies the signed-in account’s activity and program membership. The tracker reads achievement cards and highlights separately from the public profile page. A membership can be active before the highlight appears. Activity counts alone cannot confirm an award.

Profile visibility, localization and changes to GitHub’s HTML can affect card detection. If the public page is unreachable, the JSON report marks its status as `unavailable`. If the page loads without recognizable cards, the status is `no_cards_detected`. Follow the profile link to check directly.

## Privacy and tests

The CLI handles authentication. The public profile request uses no authentication. The tracker requests counts and a public repository URL, prints to standard output, and saves no reports. Review the output before sharing it, especially when using `--include-all`.

Run `python3 -m unittest -v` to test the parser and reporting logic with offline fixtures. No third-party Python packages are required.

This is an independent project. See [GitHub’s profile reference](https://docs.github.com/en/account-and-profile/reference/profile-reference) for information on badges and achievements.
