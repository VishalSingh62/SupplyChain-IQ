from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect

from app.database import normalize_mysql_connect_args


def test_normalize_hosted_mysql_ssl_uri():
    uri, args = normalize_mysql_connect_args(
        "mysql+pymysql://user:pass@mysql.aivencloud.com:12345/defaultdb?ssl-mode=REQUIRED&charset=utf8mb4"
    )
    assert "ssl-mode" not in uri
    assert "charset=utf8mb4" in uri
    assert "ssl" in args


def test_normalize_postgres_uri():
    uri, args = normalize_mysql_connect_args(
        "postgresql+psycopg2://user:pass@dpg-xyz.oregon-postgres.render.com/supplychain_iq?sslmode=require"
    )
    assert "sslmode=require" in uri
    assert args == {}


def test_alembic_migration_creates_all_supplychain_tables(tmp_path: Path, monkeypatch):
    db_file = tmp_path / "alembic_verify.db"
    uri = f"sqlite:///{db_file}"
    monkeypatch.setenv("DATABASE_URL", uri)

    from app.config import get_settings
    get_settings.cache_clear()

    cfg = Config(str(Path(__file__).resolve().parent.parent / "alembic.ini"))
    cfg.set_main_option("script_location", str(Path(__file__).resolve().parent.parent / "alembic"))
    command.upgrade(cfg, "head")

    engine = create_engine(uri)
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    expected = {
        "users",
        "categories",
        "suppliers",
        "warehouses",
        "products",
        "inventory",
        "orders",
        "order_items",
        "shipments",
        "demand_history",
        "demand_forecasts",
        "replenishment_recommendations",
        "model_performance",
        "notifications",
        "system_settings",
    }
    assert expected.issubset(tables)
