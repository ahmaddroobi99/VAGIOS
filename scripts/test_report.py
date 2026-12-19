"""Results of a test run by subsystem, from pytest's JUnit report: passed, failed, errors, skipped per category.

    .venv/bin/python -m pytest -q -p no:cacheprovider --junitxml=REPORT.xml
    .venv/bin/python scripts/test_report.py REPORT.xml

Every test file belongs to exactly one category (CATEGORIES below, from the Phase 7 test audit), so the categories add
up to the whole run and nothing is counted twice. A test file that is in no category makes this script fail: put it in
one. Subtests (unittest subTest) are counted for the whole run only, because the JUnit report keeps them as a total.
"""

from __future__ import annotations

import sys
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

CATEGORIES = {
    "unit": """a11y_focus a11y_target_scope aios appcatalog choose cli_check cli_flags clicks clispeak console_apps console_cli console_dashboard console_live console_pack context contracts controls copying draft editorext extract folderpick hints homefiles host_isolation host_tier m2 m6 makefiles memwatch menus models morning_setup orb packs perception plan_eval planning projectreport projects resultlist resume routes session_temp size_budget studio taskplan theater_cli theater_episode theater_lifecycle theater_store visualcheck voice_os windows review_reliability spend_cap suite_guards first_run""",
    "integration": """action_specs benchmark e2e_scenarios engine fileagent gate lifecycle_states longtask observed orchestrator perception_paths phase7_flow release_docs reliability scenario schedules studio_history studio_theater studio_web supervise traceability_refs ws_recovery ws_studio acceptance_procedures honest_outcomes asked_skills""",
    "speech": """app_start dictation fuzzy handsfree layla presence listen_dictation_controls listening_pins m1 m4 mic_lost parse_golden readiness speech_health voice_conditions voice_regression ws_voice""",
    "browser": """addon_js addon_prompt addon_store bridge bridge_protocol bridge_results browse browser_trials form_review m3 m5 pagedraft pageverify sourcelinks webcatalog webplace webresults ws_browser""",
    "memory": """contextstore recall remember ws_persistence task_history""",
    "safety": """actor_gateway helper_tracking effect_guard effect_enforce typing_gateway listen_gateway cloud_consent undo_cancel_gateway addon_lookup_gateway dormant_paths non_effects gateway_concurrency consent_fixes review_consent_findings recheck_consent_findings recheck2_consent_findings recheck3_consent_findings autopilot_private_text single_schedule_cancel autopilot_private_text_sweep single_schedule_cancel_more aios_isolation approvals audit_log authgate authz bound_targets c0_ratchets c1_contracts c1_owners cancel_safety capability_contract click_context click_tiers cloud_disclosure cloud_route commands console_server cross_safety dictation_commands effect_events equivalent_tiers faults file_window_targeting fileops fixes form_fill_target form_submit form_target hostile_repos injection keyactions organize ossettings patch_safety patches planned_steps prepared_specs private_state procctl project_binding readonly_confirm_gap readonly_strict revision save_check secret_withholding send_verification step_tokens target_binding target_faults task_approvals taskstore_transitions ws_files capability_coverage confirm_forgets untrusted_steps scrubbed_logs stop_anywhere quit_cleanly after_merge_pins""",
    "agents": """agentjobs agentpipes assistant autofix autonomy codehelp deepseek_routes dev_answers devtools ws_models""",
}
FILE_CATEGORY = {f"test_{name}": category for category, names in CATEGORIES.items() for name in names.split()}
ORDER = ("unit", "integration", "speech", "browser", "memory", "safety", "agents")


def tally(report: Path) -> tuple[dict[str, Counter[str]], dict[str, str]]:
    root = ET.parse(report).getroot()
    suite = root if root.tag == "testsuite" else root.find("testsuite")
    if suite is None:
        raise SystemExit(f"{report} has no testsuite")
    counts: dict[str, Counter[str]] = {category: Counter() for category in ORDER}
    unknown: set[str] = set()
    for case in suite.iter("testcase"):
        module = case.get("classname", "").split(".")
        name = module[1] if len(module) > 1 and module[0] == "tests" else module[0]
        category = FILE_CATEGORY.get(name)
        if category is None:
            unknown.add(name)
            continue
        if case.find("failure") is not None:
            outcome = "failed"
        elif case.find("error") is not None:
            outcome = "errors"
        elif case.find("skipped") is not None:
            outcome = "skipped"
        else:
            outcome = "passed"
        counts[category][outcome] += 1
    if unknown:
        raise SystemExit(f"test files in no category: {', '.join(sorted(unknown))}")
    whole = {key: suite.get(key, "0") for key in ("tests", "failures", "errors", "skipped", "time")}
    return counts, whole


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    counts, whole = tally(Path(sys.argv[1]))
    print("| Category | Files | Passed | Failed | Errors | Skipped |")
    print("|---|---:|---:|---:|---:|---:|")
    total: Counter[str] = Counter()
    for category in ORDER:
        c = counts[category]
        total.update(c)
        files = len(CATEGORIES[category].split())
        print(f"| {category} | {files} | {c['passed']} | {c['failed']} | {c['errors']} | {c['skipped']} |")
    print(f"| **all** | {len(FILE_CATEGORY)} | {total['passed']} | {total['failed']} | {total['errors']} | {total['skipped']} |")
    cases = sum(total.values())
    print(f"\nJUnit totals: {whole['tests']} tests including subtests ({cases} test cases, "
          f"{int(whole['tests']) - cases} subtests), {whole['failures']} failures, {whole['errors']} errors, "
          f"{whole['skipped']} skipped, {whole['time']} s.")
    return 1 if total["failed"] or total["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
