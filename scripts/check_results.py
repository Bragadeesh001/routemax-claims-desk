"""Checks results.csv against the decisions the written SOP requires for the 15 sample emails.

Usage, from the project root (run with -m so the claims_desk package is importable):
  uv run python -m scripts.check_results                    final decisions, after Meera approves C06 and rejects C13
  uv run python -m scripts.check_results --before-review    C06 and C13 still escalated
  uv run python -m scripts.check_results --replies          also require a non-empty draft_reply on every row
"""

import argparse
import csv
import sys

from claims_desk.config import DECISIONS, RESULT_COLUMNS, RESULTS_CSV

EXPECTED_FINAL = {
    ("C01", "SHP-1001"): ("approve", 18000),
    ("C02", "SHP-1002"): ("reject", 0),
    ("C03", "SHP-1003"): ("reject", 0),
    ("C04", "SHP-1004"): ("need_info", 0),
    ("C05", "SHP-1005"): ("need_info", 0),
    ("C06", "SHP-1006"): ("approve", 72000),
    ("C07", "SHP-1007"): ("reject", 0),
    ("C08", "SHP-0987"): ("duplicate", 0),
    ("C09", "SHP-1009"): ("approve", 7500),
    ("C10", "SHP-1010"): ("approve", 4000),
    ("C11", "SHP-1011"): ("reject", 0),
    ("C12", "SHP-1012"): ("reject", 0),
    ("C13", "SHP-1013"): ("reject", 0),
    ("C14", "SHP-1014"): ("approve", 6000),
    ("C14", "SHP-1015"): ("need_info", 0),
    ("C15", "SHP-1016"): ("not_a_claim", 0),
}

# Before Meera answers, the two claims above the approval limit are still waiting on her.
BEFORE_REVIEW_OVERRIDES = {
    ("C06", "SHP-1006"): ("escalate", 72000),
    ("C13", "SHP-1013"): ("escalate", 58000),
}


def main() -> None:
    parser = argparse.ArgumentParser(description="Check results.csv against the expected SOP decisions.")
    parser.add_argument("--before-review", action="store_true", help="expect C06 and C13 to still be escalated")
    parser.add_argument("--replies", action="store_true", help="require a non-empty draft_reply on every row")
    args = parser.parse_args()

    expected = dict(EXPECTED_FINAL)
    if args.before_review:
        expected.update(BEFORE_REVIEW_OVERRIDES)

    try:
        with open(RESULTS_CSV, newline="", encoding="utf-8-sig") as csv_file:
            reader = csv.DictReader(csv_file, restval="")
            header = reader.fieldnames
            rows = list(reader)
    except OSError as error:
        print(f"Could not read {RESULTS_CSV}: {error}")
        sys.exit(1)

    problems = []
    if header != RESULT_COLUMNS:
        problems.append(f"Columns are {header}, expected {RESULT_COLUMNS}")
    if len(rows) != len(expected):
        problems.append(f"Found {len(rows)} rows, expected {len(expected)}")

    seen = set()
    for row in rows:
        claim_id = row.get("claim_id", "")
        shipment_id = row.get("shipment_id", "")
        key = (claim_id, shipment_id)
        label = f"{claim_id} {shipment_id}"
        if key in seen:
            problems.append(f"{label}: appears more than once")
        seen.add(key)

        decision = row.get("decision", "")
        if decision not in DECISIONS:
            problems.append(f"{label}: decision '{decision}' is not one of {DECISIONS}")
        if key not in expected:
            problems.append(f"{label}: not an expected claim")
            continue

        expected_decision, expected_amount = expected[key]
        amount_text = row.get("approved_amount_inr", "")
        if decision != expected_decision or amount_text != str(expected_amount):
            problems.append(f"{label}: got {decision} {amount_text}, expected {expected_decision} {expected_amount}")
        if args.replies and row.get("draft_reply", "").strip() == "":
            problems.append(f"{label}: draft_reply is empty")

    for key in expected:
        if key not in seen:
            problems.append(f"{key[0]} {key[1]}: missing from {RESULTS_CSV}")

    if problems:
        for problem in problems:
            print(problem)
        print(f"{len(problems)} problem(s) found in {RESULTS_CSV}")
        sys.exit(1)
    print(f"All {len(expected)} rows match")


if __name__ == "__main__":
    main()
