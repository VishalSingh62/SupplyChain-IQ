import ssl
from collections.abc import Generator
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings


class Base(DeclarativeBase):
    pass


def normalize_mysql_connect_args(uri: str) -> tuple[str, dict]:
    """Normalize SQLite, PostgreSQL, and hosted MySQL SSL query params into driver-safe URI and connect_args."""
    connect_args: dict = {}
    if uri.startswith("sqlite"):
        connect_args["check_same_thread"] = False
        return uri, connect_args

    parts = urlsplit(uri)
    params = dict(parse_qsl(parts.query, keep_blank_values=True))

    if parts.scheme.startswith("postgresql"):
        if "ssl-mode" in params and "sslmode" not in params:
            params["sslmode"] = params.pop("ssl-mode").lower()
        clean_query = urlencode(params)
        clean_uri = urlunsplit((parts.scheme, parts.netloc, parts.path, clean_query, parts.fragment))
        return clean_uri, connect_args

    ssl_mode = (params.pop("ssl-mode", None) or params.pop("sslmode", None) or params.pop("ssl", None) or "").lower()

    if ssl_mode and ssl_mode not in ("disabled", "disable", "false", "0", "none"):
        ctx = ssl.create_default_context()
        if ssl_mode in ("required", "require", "preferred", "true", "1"):
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
        connect_args["ssl"] = ctx

    clean_query = urlencode(params)
    clean_uri = urlunsplit((parts.scheme, parts.netloc, parts.path, clean_query, parts.fragment))
    return clean_uri, connect_args


def _build_engine():
    settings = get_settings()
    raw_uri = settings.sqlalchemy_database_uri
    uri, connect_args = normalize_mysql_connect_args(raw_uri)
    engine = create_engine(
        uri,
        pool_pre_ping=True,
        pool_recycle=1800,
        echo=False,
        connect_args=connect_args,
    )
    if uri.startswith("sqlite"):
        @event.listens_for(engine, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()
    return engine


engine = _build_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
