"""Local fixtures only. No account, CLI credentials or network required."""
import json
import unittest
from unittest.mock import patch
from urllib.error import URLError

import badge_tracker as tracker


class ProfileTests(unittest.TestCase):
    def test_read_cards_once_and_preserve_tiers(self):
        profile = tracker.Profile()
        profile.feed("""
            <img alt="Achievement: Sample" class="achievement-badge-sidebar">
            <img class="icon achievement-badge-card" alt="Achievement: Sample"
                 src="/assets/sample-bronze-123.png">
            <img class="achievement-badge-card" alt="Achievement: Sample">
            <img class="achievement-badge-card" alt="Achievement: Other">
        """)
        self.assertEqual(profile.cards, [
            {"name": "Sample", "tier": "bronze"},
            {"name": "Other", "tier": None},
        ])

    def test_highlights_are_separate_from_achievements(self):
        profile = tracker.Profile()
        profile.feed('<span title="Label: Pro"></span>'
                     '<a href="https://docs.github.com/en/integrations/concepts/'
                     'github-developer-program">Developer Program Member</a>')
        self.assertTrue(profile.pro_visible)
        self.assertTrue(profile.developer_highlight)
        self.assertEqual(profile.cards, [])

    @patch("badge_tracker.urlopen", side_effect=URLError("offline"))
    def test_unreachable_profile_has_unknown_values(self, _):
        result = tracker.profile_data("https://github.com/example")
        self.assertEqual(result["status"], "unavailable")
        self.assertIsNone(result["cards"])
        self.assertIsNone(result["developer_highlight"])


class ReportTests(unittest.TestCase):
    def setUp(self):
        self.api = {
            "viewer": {
                "login": "example",
                "isDeveloperProgramMember": True,
                "repositoryDiscussionComments": {"totalCount": 3},
                "repositories": {"nodes": []},
            },
            "public": {"issueCount": 4},
            "merged": {"issueCount": 10},
        }

    @patch("badge_tracker.profile_data")
    def test_api_only_omits_profile_and_private_activity_by_default(self, read):
        with patch("badge_tracker.api_data", return_value=self.api) as query:
            report = tracker.build_report(api_only=True)
        read.assert_not_called()
        query.assert_called_once_with(False)
        self.assertIsNone(report["profile"])
        self.assertNotIn("all_visible_merged_prs", report)
        self.assertIsNone(report["top_public_nonfork"])
        self.assertEqual(report["accepted_repository_answers"], 3)

    def test_opt_in_does_not_infer_badges_from_counts(self):
        with patch("badge_tracker.api_data", return_value=self.api):
            report = tracker.build_report(include_all=True, api_only=True)
        self.assertEqual(report["all_visible_merged_prs"], 10)
        self.assertEqual(report["public_merged_prs"], 4)
        self.assertNotIn("Pull Shark", " ".join(tracker.describe(report)))
        self.assertEqual(json.loads(json.dumps(report)), report)

    @patch("badge_tracker.subprocess.run")
    def test_partial_graphql_errors_are_not_reported_as_zero(self, run):
        run.return_value.stdout = '{"data": {}, "errors": [{"message": "denied"}]}'
        with self.assertRaises(ValueError):
            tracker.api_data(False)
        self.assertIn("includeAll=false", run.call_args.args[0])


if __name__ == "__main__":
    unittest.main()
