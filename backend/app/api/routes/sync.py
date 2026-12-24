"""LeetCode synchronisation endpoints (manual sync from the extension)."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.errors import DATABASE_UNAVAILABLE
from app.database.session import get_db
from app.schemas.common import ErrorResponse
from app.schemas.sync import NewlySolvedQuestion, SyncRequest, SyncResult, SyncStatus
from app.services import sync_service

router = APIRouter(prefix="/sync", tags=["sync"], responses=DATABASE_UNAVAILABLE)


@router.get("/status", response_model=SyncStatus, summary="Sync state")
def get_sync_status(db: Annotated[Session, Depends(get_db)]) -> SyncStatus:
    """Stored totals and the newest stored submission.

    Incremental sync reads LeetCode's history (newest first) back to this submission.
    """
    return SyncStatus.model_validate(sync_service.get_sync_state(db))


@router.post(
    "/leetcode",
    response_model=SyncResult,
    summary="Import submissions retrieved from LeetCode",
    responses={
        422: {
            "model": ErrorResponse,
            "description": "Invalid or incomplete submission data; nothing was imported.",
        }
    },
)
def sync_leetcode(body: SyncRequest, db: Annotated[Session, Depends(get_db)]) -> SyncResult:
    """Insert the submissions that are new, then recalculate question progress.

    The extension retrieves `submissionList` pages inside the logged-in leetcode.com tab
    and sends them here; no LeetCode credentials ever reach the backend. Submissions
    already stored (same LeetCode submission ID) are skipped and never modified, so
    repeating a sync is safe. Every attempt is kept, Accepted or not. Everything happens
    in one transaction: on any error nothing is stored. Recommendation history is not
    changed; new batches simply see the updated progress.
    """
    try:
        report = sync_service.sync_submissions(
            db, [item.model_dump() for item in body.submissions], mode=body.mode.value
        )
    except sync_service.InvalidSubmissionError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    return SyncResult(
        status=report.status,
        mode=body.mode,
        total_retrieved=report.total_retrieved,
        new_submissions=report.new_submissions,
        duplicates_skipped=report.duplicates_skipped,
        unmapped_submissions=report.unmapped_submissions,
        unmapped_slugs=report.unmapped_slugs,
        newly_solved_questions=report.newly_solved_questions,
        newly_solved=[NewlySolvedQuestion.model_validate(q) for q in report.newly_solved],
        total_submissions=report.total_submissions,
        solved_questions=report.solved_questions,
        message=report.message,
    )
