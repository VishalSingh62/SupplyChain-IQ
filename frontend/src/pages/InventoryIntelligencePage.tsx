import React, { useCallback, useEffect, useState } from "react";
import { Brain, RefreshCw, Search } from "lucide-react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Card, EmptyState, ErrorBanner, KpiCard, ShapBarChart, StatusBadge } from "../components/ui/Primitives";
import { useToast } from "../context/ToastContext";
import { api } from "../lib/api";
import type { ShapFeatureItem } from "../types";

interface InventoryItem {
  id: number;
  product_id: number;
  sku: string;
  product_name: string;
  category_name: string;
  abc_class: string;
  warehouse_id: number;
  warehouse_name: string;
  warehouse_code: string;
  supplier_name: string;
  lead_time_days: number;
  quantity_on_hand: number;
  quantity_reserved: number;
  quantity_on_order: number;
  reorder_level: number;
  safety_stock: number;
  avg_daily_demand: number;
  days_of_supply: number;
  inventory_value: number;
  turnover_ratio: number;
  stockout_probability: number;
  risk_score: number;
  risk_level: string;
  estimated_stockout_date: string | null;
  excess_units: number;
  status: string;
  recommended_action: string;
}

interface InventoryOverviewResponse {
  summary: {
    total_skus: number;
    critical_count: number;
    high_risk_count: number;
    overstocked_count: number;
    healthy_count: number;
    total_inventory_value: number;
    avg_turnover: number;
  };
  abc_breakdown: Array<{ abc_class: string; sku_count: number; inventory_value: number; at_risk: number }>;
  items: InventoryItem[];
  pagination: { page: number; page_size: number; total: number };
  warehouses: Array<{ id: number; code: string; name: string }>;
  categories: Array<{ id: number; name: string }>;
}

export const InventoryIntelligencePage: React.FC = () => {
  const { showToast } = useToast();
  const [data, setData] = useState<InventoryOverviewResponse | null>(null);
  const [search, setSearch] = useState("");
  const [warehouseId, setWarehouseId] = useState("");
  const [riskLevel, setRiskLevel] = useState("");
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [rescoring, setRescoring] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [selectedExplain, setSelectedExplain] = useState<{
    item: InventoryItem;
    shap: ShapFeatureItem[];
    explanation: string;
  } | null>(null);

  const fetchInventory = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams({ page: String(page), page_size: "15" });
      if (search.trim()) params.set("search", search.trim());
      if (warehouseId) params.set("warehouse_id", warehouseId);
      if (riskLevel) params.set("risk_level", riskLevel);
      const res = await api.get<InventoryOverviewResponse>(`/api/inventory/overview?${params.toString()}`);
      setData(res);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load inventory data");
    } finally {
      setLoading(false);
    }
  }, [page, search, warehouseId, riskLevel]);

  useEffect(() => {
    void fetchInventory();
  }, [fetchInventory]);

  const handleRunRescore = async () => {
    setRescoring(true);
    try {
      await api.post("/api/inventory/predict", { retrain: true });
      showToast("Inventory stockout classifier retrained and rescored", "success");
      await fetchInventory();
    } catch (err: unknown) {
      showToast(err instanceof Error ? err.message : "Scoring failed", "error");
    } finally {
      setRescoring(false);
    }
  };

  const handleInspectShap = async (item: InventoryItem) => {
    try {
      const res = await api.post<{
        shap_explanation: ShapFeatureItem[];
        business_explanation: string;
      }>("/api/inventory/predict", {
        product_id: item.product_id,
        warehouse_id: item.warehouse_id,
      });
      setSelectedExplain({
        item,
        shap: res.shap_explanation,
        explanation: res.business_explanation,
      });
    } catch (err: unknown) {
      showToast(err instanceof Error ? err.message : "Failed to load SHAP explanation", "error");
    }
  };

  if (error && !data) return <ErrorBanner message={error} onRetry={fetchInventory} />;

  return (
    <div className="space-y-6">
      {data && (
        <>
          {/* KPIs */}
          <div className="grid grid-cols-2 lg:grid-cols-5 gap-4">
            <KpiCard label="Tracked Positions" value={String(data.summary.total_skus)} icon={<Brain className="w-4 h-4" />} accent="blue" />
            <KpiCard label="Critical Stockout" value={String(data.summary.critical_count)} icon={<Brain className="w-4 h-4" />} accent="red" />
            <KpiCard label="High Risk SKUs" value={String(data.summary.high_risk_count)} icon={<Brain className="w-4 h-4" />} accent="amber" />
            <KpiCard label="Overstocked" value={String(data.summary.overstocked_count)} icon={<Brain className="w-4 h-4" />} accent="cyan" />
            <KpiCard label="Avg Inventory Turnover" value={`${data.summary.avg_turnover}x`} icon={<Brain className="w-4 h-4" />} accent="emerald" />
          </div>

          {/* ABC Classification + Filter Bar */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <Card title="ABC Pareto Classification" subtitle="Value concentration & at-risk SKUs by class">
              <div className="h-44">
                <ResponsiveContainer>
                  <BarChart data={data.abc_breakdown}>
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
                    <XAxis dataKey="abc_class" tick={{ fill: "#94A3B8", fontSize: 12 }} />
                    <YAxis tick={{ fill: "#94A3B8", fontSize: 11 }} tickFormatter={(v) => `$${(v / 1000).toFixed(0)}k`} />
                    <Tooltip contentStyle={{ backgroundColor: "#0D1526", border: "1px solid rgba(148,163,184,0.2)", borderRadius: 10 }} />
                    <Bar dataKey="inventory_value" name="Inventory Value ($)" fill="#3B82F6" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Card>

            <Card className="lg:col-span-2" title="Filter & Re-Score Inventory Risk" subtitle="Search SKUs, filter by hub or stockout risk, and inspect SHAP drivers">
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                <div className="relative">
                  <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
                  <input
                    type="text"
                    value={search}
                    onChange={(e) => {
                      setSearch(e.target.value);
                      setPage(1);
                    }}
                    placeholder="Search SKU or product..."
                    className="w-full pl-9 pr-3 py-2 rounded-xl bg-slate-100 dark:bg-[#111C33] border border-slate-300 dark:border-slate-700 text-xs"
                  />
                </div>
                <select
                  value={warehouseId}
                  onChange={(e) => {
                    setWarehouseId(e.target.value);
                    setPage(1);
                  }}
                  className="rounded-xl bg-slate-100 dark:bg-[#111C33] border border-slate-300 dark:border-slate-700 px-3 py-2 text-xs"
                >
                  <option value="">All Warehouses</option>
                  {data.warehouses.map((w) => (
                    <option key={w.id} value={w.id}>
                      {w.code} — {w.name}
                    </option>
                  ))}
                </select>
                <select
                  value={riskLevel}
                  onChange={(e) => {
                    setRiskLevel(e.target.value);
                    setPage(1);
                  }}
                  className="rounded-xl bg-slate-100 dark:bg-[#111C33] border border-slate-300 dark:border-slate-700 px-3 py-2 text-xs"
                >
                  <option value="">All Risk Levels</option>
                  <option value="Critical">Critical</option>
                  <option value="High">High</option>
                  <option value="Medium">Medium</option>
                  <option value="Low">Low</option>
                </select>
              </div>
              <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
                <p className="text-xs text-slate-400">
                  Click any row&apos;s <strong>Explain Risk</strong> button to inspect local SHAP feature attributions.
                </p>
                <button
                  onClick={handleRunRescore}
                  disabled={rescoring}
                  className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-white text-xs font-semibold transition"
                >
                  <RefreshCw className={`w-3.5 h-3.5 ${rescoring ? "animate-spin" : ""}`} />
                  {rescoring ? "Scoring..." : "Run Shortage Classifier"}
                </button>
              </div>
            </Card>
          </div>

          {/* Selected Local SHAP Drawer */}
          {selectedExplain && (
            <Card
              title={`Explainable AI Stockout Diagnosis — ${selectedExplain.item.sku} (${selectedExplain.item.warehouse_code})`}
              subtitle={selectedExplain.explanation}
              action={
                <button onClick={() => setSelectedExplain(null)} className="text-xs text-slate-400 hover:text-white">
                  Close
                </button>
              }
            >
              <ShapBarChart items={selectedExplain.shap} mode="local" height={210} />
            </Card>
          )}

          {/* Inventory Risk Table */}
          <Card title="Inventory Shortage & Turnover Matrix" subtitle={`Showing ${data.items.length} of ${data.pagination.total} positions`}>
            {loading ? (
              <div className="py-12 text-center text-xs text-slate-400">Refreshing inventory scores...</div>
            ) : data.items.length === 0 ? (
              <EmptyState title="No matching inventory positions" description="Adjust your search or warehouse filters." />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-slate-200 dark:border-slate-800 text-slate-400">
                      <th className="pb-3">SKU / Product</th>
                      <th className="pb-3">Hub</th>
                      <th className="pb-3 text-right">On Hand</th>
                      <th className="pb-3 text-right">Daily Demand</th>
                      <th className="pb-3 text-right">Days Supply</th>
                      <th className="pb-3 text-right">Stockout Prob</th>
                      <th className="pb-3">Est. Stockout</th>
                      <th className="pb-3">Risk</th>
                      <th className="pb-3">Recommended Action</th>
                      <th className="pb-3 text-right">XAI</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 dark:divide-slate-800/70">
                    {data.items.map((item) => (
                      <tr key={item.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/30">
                        <td className="py-3">
                          <div className="font-mono font-semibold text-blue-500">{item.sku}</div>
                          <div className="text-slate-700 dark:text-slate-200 font-medium">{item.product_name}</div>
                        </td>
                        <td className="py-3 font-mono">{item.warehouse_code}</td>
                        <td className="py-3 text-right font-mono tabular-nums">{item.quantity_on_hand}</td>
                        <td className="py-3 text-right font-mono tabular-nums">{item.avg_daily_demand.toFixed(1)}</td>
                        <td className="py-3 text-right font-mono tabular-nums">{item.days_of_supply}d</td>
                        <td className="py-3 text-right font-mono font-semibold tabular-nums">
                          {(item.stockout_probability * 100).toFixed(1)}%
                        </td>
                        <td className="py-3 font-mono text-slate-400">{item.estimated_stockout_date || "—"}</td>
                        <td className="py-3">
                          <StatusBadge value={item.risk_level} />
                        </td>
                        <td className="py-3 max-w-[230px] text-[11px] text-slate-500 dark:text-slate-300">
                          {item.recommended_action}
                        </td>
                        <td className="py-3 text-right">
                          <button
                            onClick={() => handleInspectShap(item)}
                            className="px-2.5 py-1 rounded-lg bg-blue-500/10 hover:bg-blue-500/20 text-blue-400 font-medium text-[11px] transition"
                          >
                            Explain Risk
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            {/* Pagination */}
            <div className="mt-4 flex items-center justify-between text-xs text-slate-400">
              <span>
                Page {data.pagination.page} of {Math.max(1, Math.ceil(data.pagination.total / data.pagination.page_size))}
              </span>
              <div className="flex gap-2">
                <button
                  disabled={page <= 1}
                  onClick={() => setPage((p) => p - 1)}
                  className="px-3 py-1.5 rounded-lg border border-slate-700 disabled:opacity-40"
                >
                  Previous
                </button>
                <button
                  disabled={page * data.pagination.page_size >= data.pagination.total}
                  onClick={() => setPage((p) => p + 1)}
                  className="px-3 py-1.5 rounded-lg border border-slate-700 disabled:opacity-40"
                >
                  Next
                </button>
              </div>
            </div>
          </Card>
        </>
      )}
    </div>
  );
};
