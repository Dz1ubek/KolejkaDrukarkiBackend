import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.security import create_access_token, get_password_hash
from app.db.session import Base, get_db
from app.main import app
from app.models.user import User, UserRole


@pytest.fixture
def db_engine():
    """Create an isolated in-memory SQLite engine with foreign keys enabled."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    try:
        yield engine
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture
def session_maker(db_engine):
    return sessionmaker(autocommit=False, autoflush=False, bind=db_engine)


@pytest.fixture
def db_session(session_maker):
    session = session_maker()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def client(session_maker, tmp_path, monkeypatch):
    """TestClient wired to an isolated in-memory DB and temporary upload directory."""
    test_upload_dir = str(tmp_path / "uploads")
    monkeypatch.setattr("app.core.config.settings.UPLOAD_DIR", test_upload_dir)

    def override_get_db():
        session = session_maker()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


@pytest.fixture
def create_user(session_maker):
    """Factory fixture to seed a user in the test database."""

    def _create_user(
        email: str,
        username: str,
        password: str = "SecurePassword123!",
        role: UserRole = UserRole.USER,
        is_active: bool = True,
    ) -> User:
        with session_maker() as db:
            user = User(
                email=email,
                username=username,
                hashed_password=get_password_hash(password),
                role=role.value,
                is_active=is_active,
            )
            db.add(user)
            db.commit()
            db.refresh(user)
            return user

    return _create_user


@pytest.fixture
def auth_headers():
    """Return Authorization headers for a given user ID."""

    def _auth_headers(user_id: int) -> dict:
        token = create_access_token(subject=user_id)
        return {"Authorization": f"Bearer {token}"}

    return _auth_headers
