"""Test tiers.

The full suite takes about 8.5 minutes on an M1 laptop. Most of that is in a few tests that
run real end-to-end jobs over the committed data. They are marked `slow` here (by name, so
protected test files such as tests/acceptance/ need no edits).

    uv run pytest -m "not slow" -q    # fast set, about 2 minutes: run this while working
    uv run pytest tests -q            # full suite: run once before you finish

Marking a test slow never skips it from the full suite. If you add a test that takes more
than about 3 seconds, add its name below.
"""

from pathlib import Path

import pytest

# Offline rule-D SPARQL/dump fixture so ``python -m popindex update`` tests can
# claim entry rule D without network or a human dump drop. Tests that assert
# the missing-snapshot failure clear ``POPINDEX_W1_SNAPSHOT`` explicitly.
_RULE_D_FIXTURE = (
    Path(__file__).resolve().parent / "fixtures" / "universe" / "rule-d-snapshot.csv"
)


@pytest.fixture(autouse=True)
def _w1_rule_d_snapshot_env(monkeypatch):
    if _RULE_D_FIXTURE.is_file():
        monkeypatch.setenv("POPINDEX_W1_SNAPSHOT", str(_RULE_D_FIXTURE))


# Test function names (parameters ignored) that took 3 s or more, measured 2026-11-07.
SLOW = {
    "test_documented_w7_check_commands_exit_0",
    "test_documented_audit_bias_command_exits_0",
    "test_pasted_outputs_match_live_runs",
    "test_committed_data_produces_report",
    "test_run_on_committed_data_writes_report",
    "test_cli_update_end_to_end_with_no_human_input",

    "test_scores_bit_identical_v1_vs_v2_full_window",
    "test_v2_reads_vintages_without_derived",
    "test_documented_update_offline_exits_0",
    "test_real_swarm_gain_does_not_exceed_measured_bound",
    "test_agrees_with_surveys_and_catches_known_events",
    "test_migrate_script_seeds_all_sources",
    "test_synthetic_swarm_gain_does_not_exceed_measured_bound",
    "test_cli_ranks_with_trends",
    "test_cli_rank_json_shape",
    "test_partial_derived_falls_back_to_vintages_per_month",
    "test_run_on_committed_data_writes_report",
    "test_written_files_stay_under_git_cap",
    "test_real_persistent_noise_is_caught_by_comovement",
    "test_split_gain_does_not_exceed_measured_bound",
    "test_real_last_place_stays_out_of_top_10",
    "test_real_exact_consensus_copies_share_one_vote",
    "test_target_gain_does_not_exceed_measured_bound",
    "test_one_platform_day_d_pump",
    "test_pumping_last_three_days_stays_inside_option_b_bound",
    "test_one_platform_withholding_on_baseline_day",
    "test_all_platform_day_d_pump",
    "test_all_platform_withholding_on_baseline_day",
    "test_pump_d_and_withhold_baseline_all_platforms",
    "test_all_platform_last_three_days_period_bound",
    "test_pump_d_and_withhold_baseline_bottom_half_sweep",
    "test_all_platform_last_three_days_bottom_half_sweep",
    "test_all_platform_last_three_days_index130_rank_regression",
    "test_v1_still_accepted_when_no_v2",
}


def pytest_configure(config):
    config.addinivalue_line("markers", "slow: takes 3 s or more; skipped by -m 'not slow'")


def pytest_collection_modifyitems(config, items):
    for item in items:
        if item.originalname in SLOW or item.name in SLOW:
            item.add_marker(pytest.mark.slow)
