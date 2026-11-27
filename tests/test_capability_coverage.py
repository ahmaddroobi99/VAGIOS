"""Every registered capability is run on a fake by some test (detailed-b NFR-006): a ratchet.

The gateway sentinel (tests/gateway_sentinel.py) wraps every capability's run while the runtime's suites
(tests/conftest.py T6_SUITES) run, and records the name of each one whose run was called. At the end of a run that
went through all of those suites whole, tests/conftest.py judges the record against NEVER_RUN, the registered
capabilities no test of those suites runs today: a capability that is neither run nor on the list lost its test, and
one on the list that ran is taken off it. The list may only shrink.

Built on 2026-11-26 by running the T6 suites with VOICE_OS_CAPABILITY_RECORD set (the test log, NFR-006 rows).
"""

from __future__ import annotations

import dataclasses
import unittest

from tests.gateway_sentinel import coverage_problems, watching
from tests.grants import TEST_CAPABILITY, granted
from voice_os.registry import CAPABILITIES

# 116 of the 159 registered on 2026-11-26 (43 ran in the record run).
NEVER_RUN: frozenset[str] = frozenset({
    "agent_answer", "agent_board", "app_status", "cancel_agent_job", "cancel_agent_pipeline", "choose_option",
    "clear_task_context", "cli_answer", "compare_agent_answers", "copy_selection", "correct_remembered_place",
    "correct_wrong_memory", "describe_editor_extension", "discard_change", "editor_extension_commands",
    "editor_extension_settings", "explain_architecture", "explain_failures", "explain_file", "explain_project",
    "explain_with_claude", "file_changes", "find_folder", "find_home_file", "find_in_files", "find_on_page",
    "find_repository", "forget_context", "forget_project_context", "hide_details", "hide_hints",
    "install_option", "latest_file", "list_controls", "list_desktop", "list_editor_extensions", "list_files",
    "list_first_results", "list_here", "list_key_actions", "list_os_settings", "list_subfolders",
    "locate_control", "main_file", "menu_key", "move_back", "move_download", "move_files", "move_pointer",
    "nudge_pointer", "open_again", "open_best", "open_coding_agent", "open_console", "open_desktop_folder",
    "open_editor_settings", "open_extension_page", "open_file", "open_file_here", "open_folder",
    "open_folder_for", "open_here", "open_installed_app", "open_library", "open_option",
    "open_own_repositories", "open_own_repository", "open_project", "open_readme", "open_repository",
    "open_section", "open_web_place", "organize_files", "pipeline_answer", "plan_change", "project_changes",
    "project_summary", "project_tech", "propose_change", "propose_tests", "read_document",
    "read_editor_setting", "read_explorer", "read_options", "read_os_setting", "read_page", "read_report",
    "read_selection", "read_status_bar", "read_window_tabs", "recall_activity", "recent_downloads",
    "rename_files", "save_report", "scroll_pointer", "search_approved_files", "search_docs", "search_github",
    "search_here", "search_maps", "search_research", "search_web_site", "send_message", "set_editor_setting",
    "set_os_setting", "show_change", "show_details", "start_agent_pipeline", "summarize_it", "switch_tab",
    "test_results", "theme_status", "undo_editor_setting", "undo_files", "undo_os_setting", "use_option"
})


class RecordTests(unittest.TestCase):
    def test_the_sentinel_records_each_capability_it_sees_run(self):
        base = CAPABILITIES["app_status"]
        with watching() as sentinel:
            probe = dataclasses.replace(base, name=TEST_CAPABILITY, run=lambda _arguments, _ctx: "ran")
            other = dataclasses.replace(base, name="never_called_here", run=lambda _arguments, _ctx: "ran")
            with granted(capability=TEST_CAPABILITY):
                self.assertEqual(probe.run({}, None), "ran")
            self.assertEqual(sentinel.names, {TEST_CAPABILITY})
            self.assertIsNotNone(other)
        self.assertEqual(sentinel.violations, [])


class RatchetTests(unittest.TestCase):
    def test_a_lost_test_and_a_list_that_did_not_shrink_are_both_said(self):
        registered = {"a", "b", "c"}
        self.assertEqual(coverage_problems(registered, {"a", "b"}, {"c"}), [])
        lost = coverage_problems(registered, {"a"}, {"c"})
        self.assertEqual(len(lost), 1)
        self.assertIn("b", lost[0])
        grown = coverage_problems(registered, {"a", "b", "c"}, {"c"})
        self.assertEqual(len(grown), 1)
        self.assertIn("take c off", grown[0])

    def test_every_name_on_the_list_is_a_registered_capability(self):
        self.assertEqual(sorted(NEVER_RUN - set(CAPABILITIES)), [])  # a name gone from the registry leaves the list


if __name__ == "__main__":
    unittest.main()
