from datetime import date, datetime
from typing import Optional

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False, default="analyst")  # admin | analyst
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    theme_preference: Mapped[str] = mapped_column(String(16), nullable=False, default="dark")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)


class Category(Base):
    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    holding_cost_rate: Mapped[float] = mapped_column(Float, nullable=False, default=0.22)

    products: Mapped[list["Product"]] = relationship("Product", back_populates="category")


class Supplier(Base):
    __tablename__ = "suppliers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    country: Mapped[str] = mapped_column(String(80), nullable=False)
    city: Mapped[str] = mapped_column(String(80), nullable=False)
    reliability_score: Mapped[float] = mapped_column(Float, nullable=False, default=92.0)
    avg_lead_time_days: Mapped[float] = mapped_column(Float, nullable=False, default=7.0)
    lead_time_std_days: Mapped[float] = mapped_column(Float, nullable=False, default=1.5)
    on_time_rate: Mapped[float] = mapped_column(Float, nullable=False, default=91.5)
    defect_rate: Mapped[float] = mapped_column(Float, nullable=False, default=1.2)
    contact_email: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)

    products: Mapped[list["Product"]] = relationship("Product", back_populates="supplier")


class Warehouse(Base):
    __tablename__ = "warehouses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    region: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    country: Mapped[str] = mapped_column(String(80), nullable=False)
    city: Mapped[str] = mapped_column(String(80), nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    capacity_units: Mapped[int] = mapped_column(Integer, nullable=False, default=50000)
    current_utilization_pct: Mapped[float] = mapped_column(Float, nullable=False, default=72.0)
    operating_cost_per_day: Mapped[float] = mapped_column(Float, nullable=False, default=4200.0)
    on_time_dispatch_rate: Mapped[float] = mapped_column(Float, nullable=False, default=94.0)

    inventory_items: Mapped[list["Inventory"]] = relationship("Inventory", back_populates="warehouse")
    orders: Mapped[list["Order"]] = relationship("Order", back_populates="warehouse")


class Product(Base):
    __tablename__ = "products"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    sku: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(180), nullable=False)
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id", ondelete="RESTRICT"), nullable=False, index=True)
    supplier_id: Mapped[int] = mapped_column(ForeignKey("suppliers.id", ondelete="RESTRICT"), nullable=False, index=True)
    unit_price: Mapped[float] = mapped_column(Float, nullable=False)
    unit_cost: Mapped[float] = mapped_column(Float, nullable=False)
    ordering_cost: Mapped[float] = mapped_column(Float, nullable=False, default=85.0)
    holding_cost_per_unit_year: Mapped[float] = mapped_column(Float, nullable=False, default=12.0)
    shortage_cost_per_unit: Mapped[float] = mapped_column(Float, nullable=False, default=35.0)
    lead_time_days: Mapped[int] = mapped_column(Integer, nullable=False, default=7)
    reorder_level: Mapped[int] = mapped_column(Integer, nullable=False, default=120)
    safety_stock: Mapped[int] = mapped_column(Integer, nullable=False, default=45)
    abc_class: Mapped[str] = mapped_column(String(4), nullable=False, default="B")
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    category: Mapped["Category"] = relationship("Category", back_populates="products")
    supplier: Mapped["Supplier"] = relationship("Supplier", back_populates="products")
    inventory_items: Mapped[list["Inventory"]] = relationship("Inventory", back_populates="product")


class Inventory(Base):
    __tablename__ = "inventory"
    __table_args__ = (
        UniqueConstraint("product_id", "warehouse_id", name="uq_inventory_product_warehouse"),
        Index("ix_inventory_risk_level", "risk_level"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    warehouse_id: Mapped[int] = mapped_column(ForeignKey("warehouses.id", ondelete="CASCADE"), nullable=False, index=True)
    quantity_on_hand: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    quantity_reserved: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    quantity_on_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    avg_daily_demand: Mapped[float] = mapped_column(Float, nullable=False, default=10.0)
    demand_std: Mapped[float] = mapped_column(Float, nullable=False, default=2.5)
    stockout_probability: Mapped[float] = mapped_column(Float, nullable=False, default=0.05)
    risk_score: Mapped[float] = mapped_column(Float, nullable=False, default=12.0)
    risk_level: Mapped[str] = mapped_column(String(24), nullable=False, default="Low")  # Critical|High|Medium|Low
    estimated_stockout_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    excess_units: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="Healthy")  # Healthy|Low Stock|Critical|Overstocked
    last_updated: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now(), nullable=False)

    product: Mapped["Product"] = relationship("Product", back_populates="inventory_items")
    warehouse: Mapped["Warehouse"] = relationship("Warehouse", back_populates="inventory_items")


class Order(Base):
    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_number: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    warehouse_id: Mapped[int] = mapped_column(ForeignKey("warehouses.id", ondelete="RESTRICT"), nullable=False, index=True)
    order_date: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    order_priority: Mapped[str] = mapped_column(String(24), nullable=False, default="Medium")  # Critical|High|Medium|Low
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="Fulfilled")
    total_amount: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    customer_region: Mapped[str] = mapped_column(String(64), nullable=False)
    customer_country: Mapped[str] = mapped_column(String(80), nullable=False)
    customer_city: Mapped[str] = mapped_column(String(80), nullable=False)
    data_source: Mapped[str] = mapped_column(String(64), nullable=False, default="Synthetic Demonstration Dataset")

    warehouse: Mapped["Warehouse"] = relationship("Warehouse", back_populates="orders")
    items: Mapped[list["OrderItem"]] = relationship("OrderItem", back_populates="order", cascade="all, delete-orphan")
    shipments: Mapped[list["Shipment"]] = relationship("Shipment", back_populates="order")


class OrderItem(Base):
    __tablename__ = "order_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="RESTRICT"), nullable=False, index=True)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_price: Mapped[float] = mapped_column(Float, nullable=False)
    discount_pct: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    line_total: Mapped[float] = mapped_column(Float, nullable=False)

    order: Mapped["Order"] = relationship("Order", back_populates="items")
    product: Mapped["Product"] = relationship("Product")


class Shipment(Base):
    __tablename__ = "shipments"
    __table_args__ = (
        Index("ix_shipments_status_risk", "status", "risk_level"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tracking_number: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True)
    origin_warehouse_id: Mapped[int] = mapped_column(ForeignKey("warehouses.id", ondelete="RESTRICT"), nullable=False, index=True)
    carrier: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    shipping_mode: Mapped[str] = mapped_column(String(48), nullable=False)  # Standard Class|Second Class|First Class|Same Day|Air Freight
    origin_lat: Mapped[float] = mapped_column(Float, nullable=False)
    origin_lng: Mapped[float] = mapped_column(Float, nullable=False)
    destination_city: Mapped[str] = mapped_column(String(80), nullable=False)
    destination_country: Mapped[str] = mapped_column(String(80), nullable=False)
    destination_region: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    destination_lat: Mapped[float] = mapped_column(Float, nullable=False)
    destination_lng: Mapped[float] = mapped_column(Float, nullable=False)
    distance_km: Mapped[float] = mapped_column(Float, nullable=False)
    processing_time_hours: Mapped[float] = mapped_column(Float, nullable=False, default=18.0)
    scheduled_days: Mapped[float] = mapped_column(Float, nullable=False, default=4.0)
    actual_days: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="In Transit")  # Delivered|In Transit|At Risk|Delayed|Preparing
    delay_probability: Mapped[float] = mapped_column(Float, nullable=False, default=0.12)
    predicted_status: Mapped[str] = mapped_column(String(32), nullable=False, default="On-Time")  # On-Time|At Risk|Delayed
    risk_level: Mapped[str] = mapped_column(String(24), nullable=False, default="Low")
    contributing_factors_json: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    shipped_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    expected_delivery_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    delivered_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    is_simulated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    order: Mapped["Order"] = relationship("Order", back_populates="shipments")
    origin_warehouse: Mapped["Warehouse"] = relationship("Warehouse")


class DemandHistory(Base):
    __tablename__ = "demand_history"
    __table_args__ = (
        UniqueConstraint("product_id", "warehouse_id", "record_date", name="uq_demand_hist_prod_wh_date"),
        Index("ix_demand_history_date", "record_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    warehouse_id: Mapped[int] = mapped_column(ForeignKey("warehouses.id", ondelete="CASCADE"), nullable=False, index=True)
    record_date: Mapped[date] = mapped_column(Date, nullable=False)
    units_sold: Mapped[float] = mapped_column(Float, nullable=False)
    revenue: Mapped[float] = mapped_column(Float, nullable=False)
    promo_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_holiday: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    sell_price: Mapped[float] = mapped_column(Float, nullable=False)
    data_source: Mapped[str] = mapped_column(String(64), nullable=False, default="Synthetic Demonstration Dataset")


class DemandForecast(Base):
    __tablename__ = "demand_forecasts"
    __table_args__ = (
        Index("ix_demand_forecasts_lookup", "product_id", "warehouse_id", "horizon_days", "forecast_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    warehouse_id: Mapped[Optional[int]] = mapped_column(ForeignKey("warehouses.id", ondelete="CASCADE"), nullable=True, index=True)
    forecast_date: Mapped[date] = mapped_column(Date, nullable=False)
    horizon_days: Mapped[int] = mapped_column(Integer, nullable=False, default=30)
    model_name: Mapped[str] = mapped_column(String(64), nullable=False)
    predicted_demand: Mapped[float] = mapped_column(Float, nullable=False)
    lower_bound: Mapped[float] = mapped_column(Float, nullable=False)
    upper_bound: Mapped[float] = mapped_column(Float, nullable=False)
    actual_demand: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)


class ReplenishmentRecommendation(Base):
    __tablename__ = "replenishment_recommendations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    warehouse_id: Mapped[int] = mapped_column(ForeignKey("warehouses.id", ondelete="CASCADE"), nullable=False, index=True)
    current_stock: Mapped[int] = mapped_column(Integer, nullable=False)
    optimal_stock: Mapped[int] = mapped_column(Integer, nullable=False)
    reorder_point: Mapped[int] = mapped_column(Integer, nullable=False)
    safety_stock: Mapped[int] = mapped_column(Integer, nullable=False)
    eoq: Mapped[int] = mapped_column(Integer, nullable=False)
    recommended_order_qty: Mapped[int] = mapped_column(Integer, nullable=False)
    estimated_holding_cost: Mapped[float] = mapped_column(Float, nullable=False)
    estimated_shortage_cost: Mapped[float] = mapped_column(Float, nullable=False)
    potential_savings: Mapped[float] = mapped_column(Float, nullable=False)
    urgency: Mapped[str] = mapped_column(String(24), nullable=False, default="Medium")
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="Pending")  # Pending|Approved|Dismissed
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)

    product: Mapped["Product"] = relationship("Product")
    warehouse: Mapped["Warehouse"] = relationship("Warehouse")


class ModelPerformance(Base):
    __tablename__ = "model_performance"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    model_key: Mapped[str] = mapped_column(String(80), unique=True, nullable=False, index=True)
    model_name: Mapped[str] = mapped_column(String(120), nullable=False)
    task_type: Mapped[str] = mapped_column(String(32), nullable=False)  # regression | classification
    algorithm: Mapped[str] = mapped_column(String(80), nullable=False)
    is_best: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    training_status: Mapped[str] = mapped_column(String(32), nullable=False, default="Trained")
    dataset_source: Mapped[str] = mapped_column(String(120), nullable=False, default="Synthetic Demonstration Dataset")
    sample_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    mae: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    rmse: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    mape: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    r2_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    accuracy: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    precision_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    recall_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    f1_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    roc_auc: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    feature_importance_json: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    training_duration_sec: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    last_trained_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)


class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    severity: Mapped[str] = mapped_column(String(24), nullable=False, default="warning")  # critical|warning|info
    category: Mapped[str] = mapped_column(String(32), nullable=False, default="inventory")  # inventory|shipment|model|system
    entity_type: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    entity_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    is_read: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)


class SystemSetting(Base):
    __tablename__ = "system_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    setting_key: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    setting_value: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now(), nullable=False)
