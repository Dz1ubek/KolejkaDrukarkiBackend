from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError
from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import (
    create_access_token,
    create_password_reset_token,
    get_password_hash,
    verify_password,
    verify_password_reset_token,
)
from app.db.session import get_db
from app.models.user import User, UserRole
from app.schemas.auth import (
    ForgotPasswordRequest,
    LoginRequest,
    PasswordResetResponse,
    ResetPasswordRequest,
    UserRegistration,
)
from app.schemas.user import Token, UserResponse

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a regular user",
)
def register_user(payload: UserRegistration, db: Session = Depends(get_db)) -> User:
    email = str(payload.email).lower()
    existing_user = (
        db.query(User)
        .filter(or_(func.lower(User.email) == email, User.username == payload.username))
        .first()
    )
    if existing_user is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email or username is already registered",
        )

    user = User(
        email=email,
        username=payload.username,
        hashed_password=get_password_hash(payload.password),
        role=UserRole.USER.value,
        is_active=True,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email or username is already registered",
        ) from exc

    db.refresh(user)
    return user


def _authenticate_and_issue_token(identifier: str, password: str, db: Session) -> Token:
    login_name = identifier.lower()
    user = db.query(User).filter(func.lower(User.email) == login_name).first()
    if user is None:
        user = db.query(User).filter(User.username == identifier).first()

    if user is None or not verify_password(password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username/email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Inactive user account",
        )

    return Token(
        access_token=create_access_token(subject=user.id),
        user=UserResponse.model_validate(user),
    )


@router.post(
    "/login",
    response_model=Token,
    summary="Log in (supports OAuth2 form-data or JSON)",
)
async def login(
    request: Request,
    db: Session = Depends(get_db),
) -> Token:
    content_type = request.headers.get("content-type", "").lower()
    if "application/json" in content_type:
        try:
            raw_body = await request.json()
            payload = LoginRequest.model_validate(raw_body)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Invalid JSON payload",
            ) from exc
        except ValidationError as exc:
            raise RequestValidationError(exc.errors()) from exc
        return _authenticate_and_issue_token(payload.identifier, payload.password, db)

    form_data = await request.form()
    username = form_data.get("username")
    password = form_data.get("password")
    if not isinstance(username, str) or not username or not isinstance(password, str) or not password:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Form fields 'username' and 'password' are required",
        )
    return _authenticate_and_issue_token(username, password, db)


@router.post(
    "/login/json",
    response_model=Token,
    summary="Log in with JSON body and receive access token + user profile",
)
def login_json(
    payload: LoginRequest,
    db: Session = Depends(get_db),
) -> Token:
    return _authenticate_and_issue_token(payload.identifier, payload.password, db)


@router.post(
    "/forgot-password",
    response_model=PasswordResetResponse,
    summary="Request a password reset token",
)
def forgot_password(
    payload: ForgotPasswordRequest,
    db: Session = Depends(get_db),
) -> PasswordResetResponse:
    """Request a password reset link/token.

    For security against enumeration, this returns a generic success message.
    In development/debug mode, the token is also returned in the response for direct testing.
    """
    email = str(payload.email).lower()
    user = db.query(User).filter(func.lower(User.email) == email).first()

    reset_token = None
    if user is not None and user.is_active:
        reset_token = create_password_reset_token(email=user.email)

    # In development mode, expose the token so developers can test without configuring an SMTP mail server
    return PasswordResetResponse(
        message="If this email is registered, a password reset token has been generated.",
        reset_token=reset_token if settings.DEBUG else None,
    )


@router.post(
    "/reset-password",
    response_model=PasswordResetResponse,
    summary="Reset password using a token",
)
def reset_password(
    payload: ResetPasswordRequest,
    db: Session = Depends(get_db),
) -> PasswordResetResponse:
    """Submit a new password along with a valid reset token."""
    email = verify_password_reset_token(payload.token)
    if email is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired password reset token",
        )

    user = db.query(User).filter(func.lower(User.email) == email.lower()).first()
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User account not found or inactive",
        )

    user.hashed_password = get_password_hash(payload.new_password)
    db.commit()

    return PasswordResetResponse(
        message="Password has been reset successfully. You can now log in with your new password."
    )
