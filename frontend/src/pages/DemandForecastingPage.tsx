import React, { useCallback, useEffect, useState } from "react";
import { RefreshCw, Sparkles, TrendingUp } from "lucide-react";
import { Area, CartesianGrid, ComposedChart, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Card, ErrorBanner, ShapBarChart, SkeletonGrid, StatusBadge } from "../components/ui/Primitives";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { api } from "../lib/api";
import type { ShapFeatureItem } from "../types";

interface ForecastPayload {
  product_id: number | null;
  product_name: string;
  category_name: string;
  warehouse_id: number | null;
  warehouse_name: string;
  horizon_days: number;
  selected_model: string;
  dataset_source: string;
  metrics: { mae: number; rmse: number; mape: number; r2_score: number };
  model_comparison: Array<{
    model_key: string;
    model_name: string;
    algorithm: string;
    is_best: boolean;
    mae: number;
    rmse: number;
    mape: number;
    r2_score: number;
  }>;
  series: Array<{
    date: string;
    actual_demand: number | null;
    predicted_demand: number | null;
    lower_bound: number | null;
    upper_bound: number | null;
  }>;
  shap_summary: ShapFeatureItem[];
  shap_local: ShapFeatureItem[];
  business_explanation: string;
  filters: {
    products: Array<{ id: number; sku: string; name: string; category_id: number }>;
    categories: Array<{ id: number; name: string; code: string }>;
    warehouses: Array<{ id: number; code: string; name: string }>;
  };
}

export const DemandForecastingPage: React.FC = () => {
  const { isAdmin } = useAuth();
  const { showToast } = useToast();
  const [data, setData] = useState<ForecastPayload | null>(null);
  const [productId, setProductId] = useState<string>("");
  const [categoryId, setCategoryId] = useState<string>("");
  const [warehouseId, setWarehouseId] = useState<string>("");
  const [horizon, setHorizon] = useState<number>(30);
  const [loading, setLoading] = useState(true);
  const [training, setTraining] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const fetchForecast = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams({ horizon_days: String(horizon) });
      if (productId) params.set("product_id", productId);
      if (categoryId) params.set("category_id", categoryId);
      if (warehouseId) params.set("warehouse_id", warehouseId);
      const res = await api.get<ForecastPayload>(`/api/demand/forecast?${params.toString()}`);
      setData(res);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load demand forecast");
    } finally {
      setLoading(false);
    }
  }, [productId, categoryId, warehouseId, horizon]);

  useEffect(() => {
    void fetchForecast();
  }, [fetchForecast]);

  const handleRetrain = async () => {
    setTraining(true);
    try {
      const res = await api.post<{ best_algorithm: string }>("/api/demand/train", { horizon_days: horizon });
      showToast(`Demand models retrained. Winner: ${res.best_algorithm}`, "success");
      await fetchForecast();
    } catch (err: unknown) {
      showToast(err instanceof Error ? err.message : "Retraining failed", "error");
    } finally {
      setTraining(false);
    }
  };

  if (loading && !data) return <SkeletonGrid count={4} />;
  if (error && !data) return <ErrorBanner message={error} onRetry={fetchForecast} />;
  if (!data) return null;

  return (
    <div className="space-y-6">
      {/* Filter Controls */}
      <Card>
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 flex-1">
            <div>
              <label className="block text-[11px] font-medium text-slate-400 mb-1">Product SKU</label>
              <select
                value={productId}
                onChange={(e) => setProductId(e.target.value)}
                className="w-full rounded-xl bg-slate-100 dark:bg-[#111C33] border border-slate-300 dark:border-slate-700 px-3 py-2 text-xs"
              >
                <option value="">All Products Portfolio</option>
                {data.filters.products.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.sku} — {p.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-[11px] font-medium text-slate-400 mb-1">Category</label>
              <select
                value={categoryId}
                onChange={(e) => {
                  setCategoryId(e.target.value);
                  setProductId("");
                }}
                className="w-full rounded-xl bg-slate-100 dark:bg-[#111C33] border border-slate-300 dark:border-slate-700 px-3 py-2 text-xs"
              >
                <option value="">All Categories</option>
                {data.filters.categories.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-[11px] font-medium text-slate-400 mb-1">Warehouse Hub</label>
              <select
                value={warehouseId}
                onChange={(e) => setWarehouseId(e.target.value)}
                className="w-full rounded-xl bg-slate-100 dark:bg-[#111C33] border border-slate-300 dark:border-slate-700 px-3 py-2 text-xs"
              >
                <option value="">All Warehouses</option>
                {data.filters.warehouses.map((w) => (
                  <option key={w.id} value={w.id}>
                    {w.code} — {w.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-[11px] font-medium text-slate-400 mb-1">Forecast Horizon</label>
              <div className="grid grid-cols-3 gap-1.5">
                {[7, 30, 90].map((d) => (
                  <button
                    key={d}
                    onClick={() => setHorizon(d)}
                    className={`py-2 rounded-xl text-xs font-semibold border transition ${
                      horizon === d
                        ? "bg-blue-600 text-white border-blue-500"
                        : "bg-slate-100 dark:bg-[#111C33] border-slate-300 dark:border-slate-700 text-slate-500 dark:text-slate-300"
                    }`}
                  >
                    {d}D
                  </button>
                ))}
              </div>
            </div>
          </div>

          {isAdmin && (
            <button
              onClick={handleRetrain}
              disabled={training}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-white text-xs font-semibold transition"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${training ? "animate-spin" : ""}`} />
              {training ? "Training Models..." : "Retrain Forecast Models"}
            </button>
          )}
        </div>
      </Card>

      {/* Metrics Summary */}
      <div className="grid grid-cols-2 lg:grid-cols-5 gap-4">
        <Card className="!p-4">
          <div className="text-[11px] text-slate-400">Selected Champion Model</div>
          <div className="font-display text-sm font-bold text-blue-400 mt-1 flex items-center gap-1.5">
            <TrendingUp className="w-4 h-4" /> {data.selected_model}
          </div>
          <div className="text-[10px] text-slate-500 mt-1">{data.dataset_source}</div>
        </Card>
        <Card className="!p-4">
          <div className="text-[11px] text-slate-400">Validation MAE</div>
          <div className="font-display text-2xl font-bold tabular-nums mt-1">{data.metrics.mae}</div>
          <div className="text-[10px] text-slate-500">Mean Absolute Error (units)</div>
        </Card>
        <Card className="!p-4">
          <div className="text-[11px] text-slate-400">Validation RMSE</div>
          <div className="font-display text-2xl font-bold tabular-nums mt-1">{data.metrics.rmse}</div>
          <div className="text-[10px] text-slate-500">Root Mean Squared Error</div>
        </Card>
        <Card className="!p-4">
          <div className="text-[11px] text-slate-400">Validation MAPE</div>
          <div className="font-display text-2xl font-bold tabular-nums text-emerald-400 mt-1">{data.metrics.mape}%</div>
          <div className="text-[10px] text-slate-500">Mean Absolute % Error</div>
        </Card>
        <Card className="!p-4">
          <div className="text-[11px] text-slate-400">Validation R²</div>
          <div className="font-display text-2xl font-bold tabular-nums text-cyan-400 mt-1">{data.metrics.r2_score}</div>
          <div className="text-[10px] text-slate-500">Chronological Holdout Fit</div>
        </Card>
      </div>

      {/* Actual vs Predicted Chart */}
      <Card
        title={`Demand Forecast: ${data.product_name} (${data.warehouse_name})`}
        subtitle={`Chronological fit + ${data.horizon_days}-day autoregressive prediction with 90% confidence intervals`}
      >
        <div className="h-80">
          <ResponsiveContainer>
            <ComposedChart data={data.series}>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
              <XAxis dataKey="date" tick={{ fill: "#94A3B8", fontSize: 11 }} tickFormatter={(d) => d.slice(5)} axisLine={false} tickLine={false} />
              <YAxis tick={{ fill: "#94A3B8", fontSize: 11 }} axisLine={false} tickLine={false} />
              <Tooltip contentStyle={{ backgroundColor: "#0D1526", border: "1px solid rgba(148,163,184,0.2)", borderRadius: 12 }} />
              <Area type="monotone" dataKey="upper_bound" stroke="none" fill="#3B82F6" fillOpacity={0.16} name="Upper 90% CI" />
              <Area type="monotone" dataKey="lower_bound" stroke="none" fill="#060B18" fillOpacity={0.0} name="Lower 90% CI" />
              <Line type="monotone" dataKey="actual_demand" stroke="#10B981" strokeWidth={2.2} dot={false} name="Actual Demand" />
              <Line type="monotone" dataKey="predicted_demand" stroke="#3B82F6" strokeWidth={2.2} dot={false} name="Predicted Demand" />
            </ComposedChart>
          </ResponsiveContainer>
        </div>
        <div className="mt-4 p-3.5 rounded-xl bg-blue-500/10 border border-blue-500/20 flex items-start gap-2.5 text-xs text-slate-200">
          <Sparkles className="w-4 h-4 text-blue-400 shrink-0 mt-0.5" />
          <div>
            <span className="font-semibold text-blue-300">Explainable AI Forecast Narrative: </span>
            {data.business_explanation}
          </div>
        </div>
      </Card>

      {/* Model Comparison & SHAP Feature Importance */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card title="Model Benchmark Comparison" subtitle="Chronological train/test split evaluation across candidate algorithms">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-200 dark:border-slate-800 text-slate-400">
                  <th className="pb-2.5">Algorithm</th>
                  <th className="pb-2.5 text-right">MAE</th>
                  <th className="pb-2.5 text-right">RMSE</th>
                  <th className="pb-2.5 text-right">MAPE</th>
                  <th className="pb-2.5 text-right">R²</th>
                  <th className="pb-2.5 text-right">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800/70">
                {data.model_comparison.map((m) => (
                  <tr key={m.model_key}>
                    <td className="py-3 font-medium text-slate-900 dark:text-slate-100">{m.algorithm}</td>
                    <td className="py-3 text-right font-mono tabular-nums">{m.mae}</td>
                    <td className="py-3 text-right font-mono tabular-nums">{m.rmse}</td>
                    <td className="py-3 text-right font-mono tabular-nums">{m.mape}%</td>
                    <td className="py-3 text-right font-mono tabular-nums">{m.r2_score}</td>
                    <td className="py-3 text-right">
                      {m.is_best ? <StatusBadge value="Approved" /> : <span className="text-slate-500">Benchmarked</span>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>

        <Card title="Global SHAP Feature Drivers (%)" subtitle="Features driving predicted product demand across lag, calendar, and promo signals">
          <ShapBarChart items={data.shap_summary} mode="global" height={240} />
        </Card>
      </div>
    </div>
  );
};
