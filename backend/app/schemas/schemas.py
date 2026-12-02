from datetime import date, datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, EmailStr, Field


# --- Auth & Users ---
class UserCreate(BaseModel):
    email: EmailStr
    full_name: str = Field(..., min_length=2, max_length=120)
    password: str = Field(..., min_length=6, max_length=128)
    role: Literal["admin", "analyst"] = "analyst"


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    id: int
    email: EmailStr
    full_name: str
    role: str
    is_active: bool
    theme_preference: str
    created_at: datetime

    model_config = {"from_attributes": True}


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class ThemePreferenceUpdate(BaseModel):
    theme_preference: Literal["dark", "light"]


# --- Demand Forecasting ---
class DemandTrainRequest(BaseModel):
    product_id: Optional[int] = None
    warehouse_id: Optional[int] = None
    horizon_days: int = Field(default=30, ge=7, le=90)
    models: list[str] = Field(default_factory=lambda: ["xgboost", "prophet", "hist_gb"])


class DemandPoint(BaseModel):
    date: date
    actual_demand: Optional[float] = None
    predicted_demand: Optional[float] = None
    lower_bound: Optional[float] = None
    upper_bound: Optional[float] = None


class DemandForecastResponse(BaseModel):
    product_id: Optional[int] = None
    product_name: str
    category_name: Optional[str] = None
    warehouse_id: Optional[int] = None
    warehouse_name: str
    horizon_days: int
    selected_model: str
    dataset_source: str
    metrics: dict[str, Any]
    model_comparison: list[dict[str, Any]]
    series: list[DemandPoint]
    shap_summary: list[dict[str, Any]]
    business_explanation: str


# --- Inventory Prediction ---
class InventoryPredictRequest(BaseModel):
    product_id: Optional[int] = None
    warehouse_id: Optional[int] = None
    retrain: bool = False


class InventoryItemOut(BaseModel):
    id: int
    product_id: int
    sku: str
    product_name: str
    category_name: str
    abc_class: str
    warehouse_id: int
    warehouse_name: str
    warehouse_code: str
    supplier_name: str
    lead_time_days: int
    quantity_on_hand: int
    quantity_reserved: int
    quantity_on_order: int
    reorder_level: int
    safety_stock: int
    avg_daily_demand: float
    demand_std: float
    days_of_supply: float
    inventory_value: float
    turnover_ratio: float
    stockout_probability: float
    risk_score: float
    risk_level: str
    estimated_stockout_date: Optional[date] = None
    excess_units: int
    status: str
    recommended_action: str


# --- Replenishment Optimization ---
class ReplenishmentOptimizeRequest(BaseModel):
    product_id: int
    warehouse_id: int
    demand_multiplier: float = Field(default=1.0, ge=0.4, le=2.5)
    lead_time_delta_days: int = Field(default=0, ge=-5, le=21)
    service_level_target: float = Field(default=0.95, ge=0.80, le=0.995)
    holding_cost_multiplier: float = Field(default=1.0, ge=0.5, le=2.5)


class ReplenishmentOptimizeResponse(BaseModel):
    product_id: int
    sku: str
    product_name: str
    warehouse_id: int
    warehouse_name: str
    current_stock: int
    quantity_on_order: int
    optimal_stock: int
    reorder_point: int
    safety_stock: int
    eoq: int
    recommended_order_qty: int
    effective_daily_demand: float
    effective_lead_time_days: int
    estimated_holding_cost: float
    estimated_shortage_cost: float
    total_policy_cost: float
    baseline_policy_cost: float
    potential_savings: float
    stockout_days_prevented: int
    urgency: str
    reason: str
    cost_curve: list[dict[str, float]]


class ReplenishmentActionRequest(BaseModel):
    status: Literal["Pending", "Approved", "Dismissed"]


# --- Shipments & Delay Prediction ---
class DelayPredictRequest(BaseModel):
    origin_warehouse_id: int
    destination_city: str = Field(..., min_length=2, max_length=80)
    destination_country: str = Field(..., min_length=2, max_length=80)
    destination_region: str = Field(..., min_length=2, max_length=64)
    destination_lat: Optional[float] = Field(default=None, ge=-90, le=90)
    destination_lng: Optional[float] = Field(default=None, ge=-180, le=180)
    carrier: str
    shipping_mode: Literal["Standard Class", "Second Class", "First Class", "Same Day", "Air Freight"]
    order_priority: Literal["Critical", "High", "Medium", "Low"]
    processing_time_hours: float = Field(default=18.0, ge=1.0, le=240.0)
    scheduled_days: float = Field(default=4.0, ge=0.5, le=30.0)


class DelayPredictResponse(BaseModel):
    delay_probability: float
    predicted_status: str
    expected_delivery_days: float
    risk_level: str
    distance_km: float
    model_used: str
    contributing_factors: list[dict[str, Any]]
    business_explanation: str


# --- Notifications & Settings ---
class SystemSettingUpdate(BaseModel):
    setting_key: str
    setting_value: str
    description: Optional[str] = None
