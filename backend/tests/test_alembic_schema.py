from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect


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
