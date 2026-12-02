import React, { useCallback, useEffect, useState } from "react";
import {
  Activity,
  AlertTriangle,
  ArrowUpRight,
  Clock,
  DollarSign,
  Package,
  ShoppingCart,
  Sparkles,
  Target,
  Truck,
} from "lucide-react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ComposedChart,
  Line,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Link } from "react-router-dom";
import { Card, ErrorBanner, KpiCard, SkeletonGrid, StatusBadge } from "../components/ui/Primitives";
import { api } from "../lib/api";
import type { DashboardSummary } from "../types";

const HEALTH_COLORS: Record<string, string> = {
  Healthy: "#10B981",
  "Low Stock": "#F59E0B",
  Critical: "#EF4444",
  Overstocked: "#3B82F6",
};

const SHIPMENT_COLORS: Record<string, string> = {
  Delivered: "#10B981",
  "In Transit": "#3B82F6",
  "At Risk": "#F59E0B",
  Delayed: "#EF4444",
  Preparing: "#8B5CF6",
};

export const ExecutiveDashboardPage: React.FC = () => {
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [insights, setInsights] = useState<Array<{ id: string; title: string; summary: string; severity: string; estimated_impact: string }>>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [dashRes, aiRes] = await Promise.all([
        api.get<DashboardSummary>("/api/dashboard/summary"),
        api.get<{ insights: Array<{ id: string; title: string; summary: string; severity: string; estimated_impact: string }> }>("/api/ai/insights"),
      ]);
      setSummary(dashRes);
      setInsights(aiRes.insights || []);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load dashboard telemetry");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  if (loading) {
    return (
      <div className="space-y-6">
        <SkeletonGrid count={8} />
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <div className="h-80 rounded-2xl bg-slate-200/70 dark:bg-slate-800/50 animate-pulse" />
          <div className="h-80 rounded-2xl bg-slate-200/70 dark:bg-slate-800/50 animate-pulse" />
        </div>
      </div>
    );
  }

  if (error || !summary) {
    return <ErrorBanner message={error || "Dashboard unavailable"} onRetry={loadData} />;
  }

  const { kpis } = summary;

  return (
    <div className="space-y-6">
      {/* Provenance Header */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Unified real-time telemetry, ML demand forecasts, inventory risk scoring, and freight control.
          </p>
        </div>
        <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-[11px] font-medium bg-blue-500/10 text-blue-500 border border-blue-500/20">
          Dataset: {summary.data_source_badge}
        </span>
      </div>

      {/* 8 Executive KPIs */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <KpiCard
          label="Total Revenue"
          value={`$${(kpis.total_revenue / 1_000_000).toFixed(2)}M`}
          sublabel={`$${kpis.total_revenue.toLocaleString()} gross order value`}
          icon={<DollarSign className="w-4 h-4" />}
          accent="blue"
          badge="Live DB"
        />
        <KpiCard
          label="Total Orders"
          value={kpis.total_orders.toLocaleString()}
          sublabel="Fulfilled & in-flight enterprise orders"
          icon={<ShoppingCart className="w-4 h-4" />}
          accent="cyan"
        />
        <KpiCard
          label="Inventory Value"
          value={`$${(kpis.inventory_value / 1_000_000).toFixed(2)}M`}
          sublabel={`$${kpis.inventory_value.toLocaleString()} across 5 hubs`}
          icon={<Package className="w-4 h-4" />}
          accent="emerald"
        />
        <KpiCard
          label="Active Shipments"
          value={kpis.active_shipments.toLocaleString()}
          sublabel="In-transit, preparing & at-risk lanes"
          icon={<Truck className="w-4 h-4" />}
          accent="blue"
        />
        <KpiCard
          label="On-Time Delivery Rate"
          value={`${kpis.on_time_delivery_rate}%`}
          sublabel="Delivered within scheduled SLA window"
          icon={<Activity className="w-4 h-4" />}
          accent={kpis.on_time_delivery_rate >= 85 ? "emerald" : "amber"}
        />
        <KpiCard
          label="Predicted Stockouts"
          value={String(kpis.predicted_stockouts)}
          sublabel="Critical & high-risk SKU-warehouse pairs"
          icon={<AlertTriangle className="w-4 h-4" />}
          accent={kpis.predicted_stockouts > 0 ? "red" : "emerald"}
          badge="XGBoost"
        />
        <KpiCard
          label="Avg Delivery Time"
          value={`${kpis.avg_delivery_time_days} days`}
          sublabel="Mean realized transit duration"
          icon={<Clock className="w-4 h-4" />}
          accent="cyan"
        />
        <KpiCard
          label="Demand Forecast Accuracy"
          value={`${kpis.demand_forecast_accuracy}%`}
          sublabel="Chronological validation (100 − MAPE)"
          icon={<Target className="w-4 h-4" />}
          accent="emerald"
          badge="Best Model"
        />
      </div>

      {/* Row 1: Revenue Trends + Historical vs Predicted Demand */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card title="1. Revenue Trends (Weekly Rollup)" subtitle="Aggregated revenue trajectory from historical demand records">
          <div className="h-72">
            <ResponsiveContainer>
              <AreaChart data={summary.revenue_trends}>
                <defs>
                  <linearGradient id="revGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#3B82F6" stopOpacity={0.35} />
                    <stop offset="95%" stopColor="#3B82F6" stopOpacity={0.0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
                <XAxis dataKey="period" tick={{ fill: "#94A3B8", fontSize: 11 }} axisLine={false} tickLine={false} />
                <YAxis tick={{ fill: "#94A3B8", fontSize: 11 }} axisLine={false} tickLine={false} tickFormatter={(v) => `$${(v / 1000).toFixed(0)}k`} />
                <Tooltip
                  contentStyle={{ backgroundColor: "#0D1526", border: "1px solid rgba(148,163,184,0.2)", borderRadius: 12, color: "#F8FAFC" }}
                  formatter={(v: number) => [`$${Number(v).toLocaleString()}`, "Revenue"]}
                />
                <Area type="monotone" dataKey="revenue" stroke="#3B82F6" strokeWidth={2.5} fill="url(#revGrad)" />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card
          title="2. Historical vs Predicted Demand"
          subtitle="Trailing 30-day actuals & 30-day ML forecast with 90% confidence band"
          action={
            <Link to="/demand-forecasting" className="text-xs font-medium text-blue-500 hover:text-blue-400 inline-flex items-center gap-1">
              Explore <ArrowUpRight className="w-3.5 h-3.5" />
            </Link>
          }
        >
          <div className="h-72">
            <ResponsiveContainer>
              <ComposedChart data={summary.demand_comparison}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
                <XAxis dataKey="date" tick={{ fill: "#94A3B8", fontSize: 10 }} tickFormatter={(d) => d.slice(5)} axisLine={false} tickLine={false} />
                <YAxis tick={{ fill: "#94A3B8", fontSize: 11 }} axisLine={false} tickLine={false} />
                <Tooltip
                  contentStyle={{ backgroundColor: "#0D1526", border: "1px solid rgba(148,163,184,0.2)", borderRadius: 12, color: "#F8FAFC" }}
                />
                <Area type="monotone" dataKey="upper" stroke="none" fill="#06B6D4" fillOpacity={0.14} name="Upper 90% CI" />
                <Area type="monotone" dataKey="lower" stroke="none" fill="#060B18" fillOpacity={0.0} name="Lower 90% CI" />
                <Line type="monotone" dataKey="actual" stroke="#3B82F6" strokeWidth={2.2} dot={false} name="Actual Demand" />
                <Line type="monotone" dataKey="predicted" stroke="#06B6D4" strokeWidth={2.2} strokeDasharray="5 4" dot={false} name="ML Forecast" />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      {/* Row 2: Inventory Health + Shipment Status + Supply Chain Risk Overview */}
      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-6">
        <Card title="3. Inventory Health Distribution" subtitle="Classified SKU-warehouse stock positions">
          <div className="h-60 flex items-center">
            <ResponsiveContainer width="55%" height="100%">
              <PieChart>
                <Pie data={summary.inventory_health} dataKey="count" nameKey="status" innerRadius={48} outerRadius={78} paddingAngle={3}>
                  {summary.inventory_health.map((entry) => (
                    <Cell key={entry.status} fill={HEALTH_COLORS[entry.status] || "#64748B"} />
                  ))}
                </Pie>
                <Tooltip contentStyle={{ backgroundColor: "#0D1526", border: "1px solid rgba(148,163,184,0.2)", borderRadius: 10 }} />
              </PieChart>
            </ResponsiveContainer>
            <div className="w-[45%] space-y-2.5">
              {summary.inventory_health.map((item) => (
                <div key={item.status} className="flex items-center justify-between text-xs">
                  <div className="flex items-center gap-2">
                    <span className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: HEALTH_COLORS[item.status] || "#64748B" }} />
                    <span className="text-slate-600 dark:text-slate-300">{item.status}</span>
                  </div>
                  <span className="font-mono font-semibold tabular-nums">{item.count}</span>
                </div>
              ))}
            </div>
          </div>
        </Card>

        <Card title="4. Shipment Status Distribution" subtitle="Network-wide freight execution state">
          <div className="h-60">
            <ResponsiveContainer>
              <BarChart data={summary.shipment_distribution}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
                <XAxis dataKey="status" tick={{ fill: "#94A3B8", fontSize: 11 }} axisLine={false} tickLine={false} />
                <YAxis tick={{ fill: "#94A3B8", fontSize: 11 }} axisLine={false} tickLine={false} />
                <Tooltip contentStyle={{ backgroundColor: "#0D1526", border: "1px solid rgba(148,163,184,0.2)", borderRadius: 10 }} />
                <Bar dataKey="count" radius={[8, 8, 0, 0]}>
                  {summary.shipment_distribution.map((entry) => (
                    <Cell key={entry.status} fill={SHIPMENT_COLORS[entry.status] || "#3B82F6"} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card
          title="10. Supply Chain Risk Overview"
          subtitle="Composite multi-factor operational risk index"
          action={<StatusBadge value={summary.risk_overview.composite_score > 50 ? "High" : "Medium"} />}
        >
          <div className="flex items-baseline justify-between mb-4">
            <div>
              <span className="font-display text-3xl font-bold tabular-nums text-slate-900 dark:text-white">
                {summary.risk_overview.composite_score}
              </span>
              <span className="text-xs text-slate-400 ml-1">/ 100 Risk Index</span>
            </div>
            <Link to="/risk-center" className="text-xs font-medium text-blue-500 hover:text-blue-400">
              Risk Center &rarr;
            </Link>
          </div>
          <div className="space-y-3">
            {[
              { label: "Inventory Stockout Exposure", val: summary.risk_overview.inventory_risk, color: "bg-red-500" },
              { label: "Logistics Delay Risk", val: summary.risk_overview.logistics_risk, color: "bg-amber-500" },
              { label: "Supplier Lead-Time Variance", val: summary.risk_overview.supplier_risk, color: "bg-blue-500" },
              { label: "Demand Volatility (CV)", val: summary.risk_overview.demand_volatility, color: "bg-cyan-500" },
            ].map((bar) => (
              <div key={bar.label}>
                <div className="flex justify-between text-xs mb-1">
                  <span className="text-slate-500 dark:text-slate-400">{bar.label}</span>
                  <span className="font-mono font-semibold tabular-nums">{bar.val}%</span>
                </div>
                <div className="h-2 rounded-full bg-slate-200 dark:bg-slate-800 overflow-hidden">
                  <div className={`h-full rounded-full ${bar.color}`} style={{ width: `${Math.min(100, bar.val)}%` }} />
                </div>
              </div>
            ))}
          </div>
        </Card>
      </div>

      {/* Row 3: Warehouse Performance + Top-Selling Products */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card title="5. Warehouse Performance" subtitle="Utilization % vs On-Time Dispatch SLA across global hubs">
          <div className="h-64">
            <ResponsiveContainer>
              <BarChart data={summary.warehouse_performance}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
                <XAxis dataKey="code" tick={{ fill: "#94A3B8", fontSize: 11 }} axisLine={false} tickLine={false} />
                <YAxis domain={[0, 100]} tick={{ fill: "#94A3B8", fontSize: 11 }} axisLine={false} tickLine={false} />
                <Tooltip contentStyle={{ backgroundColor: "#0D1526", border: "1px solid rgba(148,163,184,0.2)", borderRadius: 10 }} />
                <Bar dataKey="utilization_pct" name="Utilization %" fill="#3B82F6" radius={[6, 6, 0, 0]} />
                <Bar dataKey="on_time_dispatch_rate" name="On-Time Dispatch %" fill="#10B981" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card title="6. Top-Selling Products" subtitle="Highest revenue SKUs with ABC Pareto classification">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-200 dark:border-slate-800 text-slate-500 dark:text-slate-400">
                  <th className="pb-2.5 font-medium">SKU</th>
                  <th className="pb-2.5 font-medium">Product</th>
                  <th className="pb-2.5 font-medium">Class</th>
                  <th className="pb-2.5 font-medium text-right">Units</th>
                  <th className="pb-2.5 font-medium text-right">Revenue</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800/70">
                {summary.top_products.map((p) => (
                  <tr key={p.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/30">
                    <td className="py-2.5 font-mono font-semibold text-blue-500">{p.sku}</td>
                    <td className="py-2.5 font-medium text-slate-800 dark:text-slate-200">{p.name}</td>
                    <td className="py-2.5">
                      <span className="px-2 py-0.5 rounded bg-blue-500/10 text-blue-400 font-mono text-[10px] font-bold">
                        {p.abc_class}
                      </span>
                    </td>
                    <td className="py-2.5 text-right font-mono tabular-nums">{p.units_sold.toLocaleString()}</td>
                    <td className="py-2.5 text-right font-mono font-semibold tabular-nums">${p.revenue.toLocaleString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      </div>

      {/* Row 4: Low-Stock Alerts + AI Business Insights + Recent Shipments */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
        <Card
          title="7. Low-Stock Alerts"
          subtitle="ML-predicted stockouts requiring action"
          action={
            <Link to="/replenishment" className="text-xs font-medium text-blue-500 hover:text-blue-400">
              Optimize &rarr;
            </Link>
          }
        >
          <div className="space-y-3">
            {summary.low_stock_alerts.map((a) => (
              <div
                key={a.inventory_id}
                className="p-3 rounded-xl bg-slate-50 dark:bg-[#111C33]/80 border border-slate-200/80 dark:border-slate-800 flex items-center justify-between gap-3"
              >
                <div className="min-w-0">
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-xs font-semibold text-blue-400">{a.sku}</span>
                    <span className="text-[11px] text-slate-400">{a.warehouse_code}</span>
                  </div>
                  <div className="text-xs font-medium text-slate-800 dark:text-slate-200 truncate mt-0.5">
                    {a.product_name}
                  </div>
                  <div className="text-[11px] text-slate-500 dark:text-slate-400 mt-0.5">
                    On hand: <b className="text-slate-200">{a.quantity_on_hand}</b> / ROP {a.reorder_level}
                    {a.estimated_stockout_date && ` • Est out ${a.estimated_stockout_date}`}
                  </div>
                </div>
                <div className="text-right shrink-0">
                  <StatusBadge value={a.risk_level} />
                  <div className="text-[11px] font-mono text-red-400 mt-1">{(a.stockout_probability * 100).toFixed(0)}% prob</div>
                </div>
              </div>
            ))}
          </div>
        </Card>

        <Card
          title="8. AI-Generated Business Insights"
          subtitle="Actionable decisions derived from ML & SciPy engines"
          action={
            <Link to="/ai-insights" className="text-xs font-medium text-blue-500 hover:text-blue-400">
              All Insights &rarr;
            </Link>
          }
        >
          <div className="space-y-3">
            {insights.slice(0, 4).map((ins) => (
              <div
                key={ins.id}
                className="p-3.5 rounded-xl bg-gradient-to-br from-blue-500/5 to-cyan-500/5 border border-blue-500/20"
              >
                <div className="flex items-center justify-between gap-2 mb-1">
                  <span className="inline-flex items-center gap-1 text-[11px] font-semibold text-blue-400">
                    <Sparkles className="w-3 h-3" /> {ins.title}
                  </span>
                </div>
                <p className="text-[11px] text-slate-600 dark:text-slate-300 leading-relaxed">{ins.summary}</p>
                <div className="mt-2 text-[11px] font-semibold text-emerald-500">{ins.estimated_impact}</div>
              </div>
            ))}
          </div>
        </Card>

        <Card
          title="9. Recent Shipment Activity"
          subtitle="Latest freight dispatches & delay risk"
          action={
            <Link to="/shipments" className="text-xs font-medium text-blue-500 hover:text-blue-400">
              Track Map &rarr;
            </Link>
          }
        >
          <div className="space-y-2.5">
            {summary.recent_shipments.map((s) => (
              <div
                key={s.id}
                className="p-2.5 rounded-xl border border-slate-200/80 dark:border-slate-800/80 flex items-center justify-between gap-2 text-xs"
              >
                <div className="min-w-0">
                  <div className="font-mono font-semibold text-slate-900 dark:text-slate-100">{s.tracking_number}</div>
                  <div className="text-[11px] text-slate-500 dark:text-slate-400 truncate">
                    {s.origin_code} &rarr; {s.destination} • {s.carrier}
                  </div>
                </div>
                <div className="text-right shrink-0">
                  <StatusBadge value={s.status} />
                  <div className="text-[10px] font-mono text-slate-400 mt-1">
                    Delay {(s.delay_probability * 100).toFixed(0)}%
                  </div>
                </div>
              </div>
            ))}
          </div>
        </Card>
      </div>
    </div>
  );
};
