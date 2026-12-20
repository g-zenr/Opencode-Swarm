"""Run selected catalog regressions with the standard library and local Git."""
import argparse
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / ".opencode/skills/opencode-swarm/scripts"))
from evaluate import catalog
from assertions import ScenarioResult

# Catalog text is data. Only these explicitly reviewed tests are executable.
CASES = {
    "001": "test_storage.Storage.test_pagination_ties",
    "004": "test_storage.Storage.test_zero_price",
    "007": "test_storage.Storage.test_last_local_day",
    "014": "test_storage.Storage.test_optional_category",
    "016": "test_storage.Storage.test_checkpointed_import",
    "018": "test_storage.Storage.test_bulk_assignment",
    "023": "test_storage.Storage.test_refund_limit",
    "027": "test_storage.Storage.test_primary_address",
    "041": "test_quality.QualityTests.test_forwarding_wrapper_and_public_boundary",
    "042": "test_quality.QualityTests.test_name_and_comment_cleanup",
    "043": "test_quality.QualityTests.test_frontend_backend_repair",
    "044": "test_quality.QualityTests.test_noise_is_visible_without_blocking",
    "045": "test_quality.QualityTests.test_logged_failure_still_returns_success",
    "049": "test_quality.QualityTests.test_duplicate_test_bodies",
    "050": "test_quality.QualityTests.test_type_escape_and_repair",
    "061": "test_storage.Storage.test_idempotent_order",
    "062": "test_storage.Storage.test_concurrent_edits",
    "066": "test_storage.Storage.test_batched_lookup",
    "071": "test_storage.Storage.test_required_column",
    "072": "test_storage.Storage.test_active_username",
    "073": "test_storage.Storage.test_last_unit",
    "074": "test_storage.Storage.test_report_plan",
    "075": "test_payments.Payments.test_referenced_shift_cannot_be_deleted",
    "076": "test_storage.Storage.test_failed_credit",
    "077": "test_storage.Storage.test_backfill_restart",
    "078": "test_storage.Storage.test_rename_round_trip",
    "079": "test_storage.Storage.test_archive_during_edit",
    "080": "test_storage.Storage.test_stream_sequence",
    "090": "test_journey.Journey.test_storage_failure_redacts_internal_error",
    "094": "test_guards.BoundaryTests.test_cycle_boundary",
    "096": "test_supervisor.SupervisorTests.test_inspect_quota_preserves_checkpoint",
    "097": "test_supervisor.SupervisorTests.test_recover_interrupted_wave_does_not_replay_verified_work",
    "098": "test_supervisor.SupervisorTests.test_preview_matches_file_ownership",
    "099": "test_quality.QualityTests.test_evidence_tied_to_revision",
    "100": "test_supervisor.SupervisorTests.test_repeated_failure_stops_with_evidence",
}


def run(selected):
    tasks = catalog(ROOT / "evals/scenarios.tsv")
    if not selected or len(selected) != len(set(selected)) or not set(selected) <= CASES.keys():
        raise ValueError("supply distinct supported scenario IDs")
    rows = []
    for key in selected:
        suite = unittest.defaultTestLoader.loadTestsFromName(CASES[key])
        result = ScenarioResult()
        suite.run(result)
        passed = (result.wasSuccessful() and result.testsRun == 1 and not result.skipped
                  and not result.expectedFailures and bool(result.observed.lines))
        for _, details in result.errors + result.failures:
            print(details, file=sys.stderr)
        rows.append(dict(id=key, category=tasks[key]["category"], test=CASES[key],
                         status="PASS" if passed else "FAIL"))
    return dict(mode="offline-regression", catalog_size=len(tasks), cases=rows,
                passed=sum(row["status"] == "PASS" for row in rows), model_trials=0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", choices=CASES, action="append")
    args = parser.parse_args()
    try:
        report = run(args.case or list(CASES))
    except ValueError as error:
        parser.error(str(error))
    print(json.dumps(report, indent=2))
    sys.exit(int(report["passed"] != len(report["cases"])))
