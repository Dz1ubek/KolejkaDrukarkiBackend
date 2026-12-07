from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_active_admin
from app.db.session import get_db
from app.models.print_error import PrintError
from app.models.print_job import PrintJob
from app.models.user import User
from app.schemas.print_error import PrintErrorCreate, PrintErrorResponse

router = APIRouter(
    prefix="/admin/print-errors",
    tags=["Admin - Print Error Management"],
    dependencies=[Depends(get_current_active_admin)],
)


@router.post(
    "",
    response_model=PrintErrorResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Log a print failure incident (Admin only)",
)
def create_print_error(
    payload: PrintErrorCreate,
    current_admin: User = Depends(get_current_active_admin),
    db: Session = Depends(get_db),
):
    """Log an internal incident report for a failed print (e.g. nozzle clog, filament runout).

    This is an internal operator log and does not expose a 'FAILED' status to the end user.
    """
    job = db.query(PrintJob).filter(PrintJob.id == payload.job_id).first()
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Print job not found",
        )

    print_error = PrintError(
        job_id=job.id,
        error_type=payload.error_type.value,
        description=payload.description,
        reported_by_user_id=current_admin.id,
    )
    db.add(print_error)
    db.commit()
    db.refresh(print_error)
    return print_error


@router.get(
    "",
    response_model=List[PrintErrorResponse],
    summary="List reported print errors (Admin only)",
)
def list_print_errors(
    job_id: Optional[int] = Query(None, gt=0, description="Filter by print job ID"),
    current_admin: User = Depends(get_current_active_admin),
    db: Session = Depends(get_db),
):
    """Retrieve all internal print error incident reports."""
    query = db.query(PrintError)
    if job_id is not None:
        query = query.filter(PrintError.job_id == job_id)

    return query.order_by(PrintError.created_at.desc(), PrintError.id.desc()).all()
