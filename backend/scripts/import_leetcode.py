"""Controlled initial/manual import CLI for LeetCode catalogue and submission history.

Usage (from `backend/`):
    python -m scripts.import_leetcode
    python -m scripts.import_leetcode --questions-only
    python -m scripts.import_leetcode --submissions-only
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

# Allow running directly as `python scripts/import_leetcode.py` from `backend/`.
_BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from app.database.session import SessionLocal
from app.integrations.leetcode.client import DEFAULT_CDP_URL, LeetCodeGraphQLSource
from app.services.sync_service import FullImportReport, run_full_import


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Idempotently import LeetCode questions and personal submissions into PostgreSQL."
    )
    parser.add_argument(
        "--cdp-url",
        default=DEFAULT_CDP_URL,
        help=f"Chrome DevTools Protocol URL for authenticated submission retrieval (default: {DEFAULT_CDP_URL}).",
    )
    parser.add_argument(
        "--questions-only",
        action="store_true",
        help="Import only the public question catalogue and topics.",
    )
    parser.add_argument(
        "--submissions-only",
        action="store_true",
        help="Import only personal submission history (requires existing questions for mapping).",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=0.25,
        help="Polite delay in seconds between GraphQL page requests (default: 0.25).",
    )
    return parser.parse_args()


def print_report(report: FullImportReport) -> None:
    """Display human-readable import counts and calculated progress summary."""
    print("=== LeetCode Import Report ===")
    if report.question_stats is not None:
        qs = report.question_stats
        print(
            "Question Catalogue:\n"
            f"  Fetched:                 {qs.fetched}\n"
            f"  Questions inserted:      {qs.questions_inserted}\n"
            f"  Questions updated:       {qs.questions_updated}\n"
            f"  Questions unchanged:     {qs.questions_unchanged}\n"
            f"  Topics inserted:         {qs.topics_inserted}\n"
            f"  Topics updated:          {qs.topics_updated}\n"
            f"  QuestionTopics added:    {qs.question_topics_inserted}\n"
            f"  QuestionTopics removed:  {qs.question_topics_removed}\n"
            f"  Submissions reconciled:  {qs.submissions_reconciled}"
        )

    if report.submission_stats is not None:
        ss = report.submission_stats
        print(
            "Personal Submissions:\n"
            f"  Fetched:                 {ss.fetched}\n"
            f"  Inserted:                {ss.inserted}\n"
            f"  Updated:                 {ss.updated}\n"
            f"  Unchanged:               {ss.unchanged}\n"
            f"  Unmapped in this batch:  {ss.unmapped_count}"
        )
        if ss.unmapped_submissions:
            print("  Unmapped submission details:")
            for item in ss.unmapped_submissions:
                print(
                    f"    - #{item.leetcode_submission_id}: {item.question_title} "
                    f"(slug={item.question_title_slug}, status={item.status_display})"
                )

    s = report.summary
    print(
        "Database Progress Summary:\n"
        f"  1. Total questions in catalogue:   {s.total_catalogue_questions}\n"
        f"  2. Total submissions in DB:        {s.total_submissions}\n"
        f"  3. Total Accepted attempts:        {s.total_accepted_attempts}\n"
        f"  4. Unique questions solved:        {s.unique_questions_solved}\n"
        f"  5. Unique questions not yet solved:{s.unique_questions_unsolved}\n"
        f"  6. Total questions attempted:      {s.questions_attempted}\n"
        f"  7. Unmapped submissions in DB:     {s.unmapped_submissions_count}"
    )


def main() -> None:
    args = parse_args()
    if args.questions_only and args.submissions_only:
        raise SystemExit("Cannot pass both --questions-only and --submissions-only.")

    source = LeetCodeGraphQLSource(
        cdp_url=args.cdp_url,
        request_delay_seconds=args.delay,
    )
    with SessionLocal() as db:
        report = run_full_import(
            db,
            source,
            import_catalogue=not args.submissions_only,
            import_submission_history=not args.questions_only,
        )
    print_report(report)


if __name__ == "__main__":
    main()
