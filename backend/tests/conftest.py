"""Pytest fixtures: test DB, async client, mocked NW, JWT helpers."""

from __future__ import annotations

from collections.abc import AsyncGenerator
from datetime import UTC, datetime, timedelta

import httpx
import pytest
import pytest_asyncio
import respx
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from testcontainers.postgres import PostgresContainer

from app.config import settings as _settings
from app.core.security import create_access_token, create_refresh_token
from app.database import Base, get_db
from app.main import app
from app.models import Employee
from app.models.refresh_token import RefreshToken


@pytest.fixture(scope="session", autouse=True)
def test_rsa_keys(tmp_path_factory):
    """Generate a temporary RSA key pair and patch settings so tests don't need real PEM files."""
    from app.config import settings
    from app.core.security import _key_cache

    tmp = tmp_path_factory.mktemp("keys")
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    priv_path = tmp / "jwt_private.pem"
    pub_path = tmp / "jwt_public.pem"

    priv_path.write_bytes(
        private_key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.TraditionalOpenSSL,
            serialization.NoEncryption(),
        )
    )
    pub_path.write_bytes(
        private_key.public_key().public_bytes(
            serialization.Encoding.PEM,
            serialization.PublicFormat.SubjectPublicKeyInfo,
        )
    )

    settings.jwt_private_key_path = str(priv_path)
    settings.jwt_public_key_path = str(pub_path)
    # Pre-populate the key cache so all tests use the temp keys
    _key_cache[str(priv_path)] = priv_path.read_text()
    _key_cache[str(pub_path)] = pub_path.read_text()


@pytest.fixture(scope="session")
def postgres_container():
    with PostgresContainer("postgres:16-alpine") as pg:
        yield pg


@pytest_asyncio.fixture
async def db_session(postgres_container):
    url = postgres_container.get_connection_url().replace("psycopg2", "asyncpg")
    engine = create_async_engine(url, echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    Session = async_sessionmaker(engine, expire_on_commit=False)
    async with Session() as session:
        yield session

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest_asyncio.fixture
async def client(db_session) -> AsyncGenerator[AsyncClient, None]:
    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def admin_employee(db_session) -> Employee:
    emp = Employee(
        nw_user_id="nw_admin",
        email="admin@test.com",
        name="Test Admin",
        department="IT",
        role="admin",
    )
    db_session.add(emp)
    await db_session.flush()
    return emp


@pytest_asyncio.fixture
async def user_employee(db_session) -> Employee:
    emp = Employee(
        nw_user_id="nw_user",
        email="user@test.com",
        name="Test User",
        department="개발팀",
        role="user",
    )
    db_session.add(emp)
    await db_session.flush()
    return emp


@pytest.fixture
def admin_token(admin_employee) -> str:
    return create_access_token(admin_employee.id, "admin")


@pytest.fixture
def user_token(user_employee) -> str:
    return create_access_token(user_employee.id, "user")


@pytest_asyncio.fixture
async def user_refresh_token(db_session, user_employee) -> str:
    """Issue a properly stored refresh token for user_employee."""
    token_str, jti, fid = create_refresh_token(user_employee.id)
    db_session.add(RefreshToken(
        jti=jti,
        family_id=fid,
        employee_id=user_employee.id,
        expires_at=datetime.now(UTC) + timedelta(days=_settings.jwt_refresh_expire_days),
    ))
    await db_session.flush()
    return token_str


@pytest.fixture
def nw_mock(monkeypatch):
    """Mock all Naver Works API calls — they always succeed."""
    import app.core.deps as deps_module
    from app.integrations.naver_works import NaverWorksClient

    monkeypatch.setattr(_settings, "nw_bot_id", "test_bot")
    monkeypatch.setattr(_settings, "nw_notification_channel_id", "test_channel")
    # Force the singleton to re-init so it picks up the patched settings
    monkeypatch.setattr(deps_module, "_nw_client", None)

    async def _fake_service_token(self: NaverWorksClient) -> str:
        return "fake_service_token"

    monkeypatch.setattr(NaverWorksClient, "_get_service_token", _fake_service_token)

    with respx.mock(assert_all_called=False) as mock:
        mock.post(url__regex=r".*/bots/.*/channels/.*/messages").mock(
            return_value=httpx.Response(201, json={})
        )
        mock.post(url__regex=r".*/bots/.*/users/.*/messages").mock(
            return_value=httpx.Response(201, json={})
        )
        yield mock
