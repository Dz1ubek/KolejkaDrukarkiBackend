from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_active_admin, get_current_user
from app.db.session import get_db
from app.models.printer import Printer
from app.models.user import User
from app.schemas.printer import PrinterCreate, PrinterResponse, PrinterUpdate

router = APIRouter(prefix="/printers", tags=["Printers"])


def _duplicate_name_error() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail="Printer name already exists",
    )


@router.post(
    "",
    response_model=PrinterResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a printer",
)
def create_printer(
    payload: PrinterCreate,
    current_admin: User = Depends(get_current_active_admin),
    db: Session = Depends(get_db),
):
    printer = Printer(**payload.model_dump())
    db.add(printer)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise _duplicate_name_error() from exc
    db.refresh(printer)
    return printer


@router.get("", response_model=List[PrinterResponse], summary="List printers")
def list_printers(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return db.query(Printer).order_by(Printer.id).all()


@router.get(
    "/{printer_id}",
    response_model=PrinterResponse,
    summary="Get a printer by ID",
)
def get_printer(
    printer_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    printer = db.query(Printer).filter(Printer.id == printer_id).first()
    if printer is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Printer not found")
    return printer


@router.patch(
    "/{printer_id}",
    response_model=PrinterResponse,
    summary="Update a printer",
)
def update_printer(
    printer_id: int,
    payload: PrinterUpdate,
    current_admin: User = Depends(get_current_active_admin),
    db: Session = Depends(get_db),
):
    printer = db.query(Printer).filter(Printer.id == printer_id).first()
    if printer is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Printer not found")

    update_data = payload.model_dump(exclude_unset=True)
    if "name" in update_data:
        existing_printer = (
            db.query(Printer)
            .filter(Printer.name == update_data["name"], Printer.id != printer_id)
            .first()
        )
        if existing_printer is not None:
            raise _duplicate_name_error()

    for field, value in update_data.items():
        setattr(printer, field, value)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise _duplicate_name_error() from exc
    db.refresh(printer)
    return printer


@router.delete(
    "/{printer_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a printer",
)
def delete_printer(
    printer_id: int,
    current_admin: User = Depends(get_current_active_admin),
    db: Session = Depends(get_db),
):
    printer = db.query(Printer).filter(Printer.id == printer_id).first()
    if printer is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Printer not found")
    db.delete(printer)
    db.commit()
