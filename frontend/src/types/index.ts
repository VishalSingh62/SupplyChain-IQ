export interface User {
  id: number;
  email: string;
  full_name: string;
  role: "admin" | "analyst";
  is_active: boolean;
  theme_preference: "dark" | "light";
  created_at: string;
}

export interface DashboardSummary {
  kpis: {
    total_revenue: number;
    total_orders: number;
    inventory_value: number;
    active_shipments: number;
    on_time_delivery_rate: number;
    predicted_stockouts: number;
    avg_delivery_time_days: number;
    demand_forecast_accuracy: number;
  };
  revenue_trends: Array<{ period: string; revenue: number; units: number }>;
  demand_comparison: Array<{
    date: string;
    actual: number | null;
    predicted: number | null;
    lower: number | null;
    upper: number | null;
  }>;
  inventory_health: Array<{ status: string; count: number }>;
  shipment_distribution: Array<{ status: string; count: number }>;
  warehouse_performance: Array<{
    id: number;
    code: string;
    name: string;
    region: string;
    utilization_pct: number;
    on_time_dispatch_rate: number;
    inventory_value: number;
    at_risk_skus: number;
  }>;
  top_products: Array<{
    id: number;
    sku: string;
    name: string;
    abc_class: string;
    category: string;
    units_sold: number;
    revenue: number;
  }>;
  low_stock_alerts: Array<{
    inventory_id: number;
    product_id: number;
    sku: string;
    product_name: string;
    warehouse_id: number;
    warehouse_code: string;
    quantity_on_hand: number;
    reorder_level: number;
    stockout_probability: number;
    risk_level: string;
    estimated_stockout_date: string | null;
  }>;
  recent_shipments: Array<{
    id: number;
    tracking_number: string;
    origin_code: string;
    destination: string;
    carrier: string;
    shipping_mode: string;
    status: string;
    delay_probability: number;
    risk_level: string;
    shipped_at: string;
  }>;
  risk_overview: {
    composite_score: number;
    inventory_risk: number;
    logistics_risk: number;
    supplier_risk: number;
    demand_volatility: number;
  };
  data_source_badge: string;
}

export interface ShapFeatureItem {
  feature: string;
  label: string;
  mean_abs_shap?: number;
  importance_pct?: number;
  mean_signed_shap?: number;
  direction?: string;
  feature_value?: number;
  shap_value?: number;
  impact?: "positive" | "negative";
}

export interface NotificationItem {
  id: number;
  title: string;
  message: string;
  severity: "critical" | "warning" | "info";
  category: string;
  entity_type?: string;
  entity_id?: number;
  is_read: boolean;
  created_at: string;
}
