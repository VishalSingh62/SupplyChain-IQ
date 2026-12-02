import React, { useCallback, useEffect, useState } from "react";
import { Check, Sliders, X } from "lucide-react";
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Card, ErrorBanner, KpiCard, StatusBadge } from "../components/ui/Primitives";
import { useToast } from "../context/ToastContext";
import { api } from "../lib/api";

interface Recommendation {
  id: number;
  product_id: number;
  sku: string;
  product_name: string;
  warehouse_id: number;
  warehouse_code: string;
  warehouse_name: string;
  current_stock: number;
  optimal_stock: number;
  reorder_point: number;
  safety_stock: number;
  eoq: number;
  recommended_order_qty: number;
  estimated_holding_cost: number;
  estimated_shortage_cost: number;
  potential_savings: number;
  urgency: string;
  reason: string;
  status: string;
}

interface OptimizeSimResponse {
  product_id: number;
  sku: string;
  product_name: string;
  warehouse_id: number;
  warehouse_name: string;
  current_stock: number;
  quantity_on_order: number;
  optimal_stock: number;
  reorder_point: number;
  safety_stock: number;
  eoq: number;
  recommended_order_qty: number;
  effective_daily_demand: number;
  effective_lead_time_days: number;
  estimated_holding_cost: number;
  estimated_shortage_cost: number;
  total_policy_cost: number;
  baseline_policy_cost: number;
  potential_savings: number;
  stockout_days_prevented: number;
  urgency: string;
  reason: string;
  cost_curve: Array<{ order_qty: number; holding_cost: number; ordering_cost: number; shortage_cost: number; total_cost: number }>;
}

export const AiReplenishmentPage: React.FC = () => {
  const { showToast } = useToast();
  const [recs, setRecs] = useState<Recommendation[]>([]);
  const [products, setProducts] = useState<Array<{ id: number; sku: string; name: string }>>([]);
  const [warehouses, setWarehouses] = useState<Array<{ id: number; code: string; name: string }>>([]);
  const [totalSavings, setTotalSavings] = useState(0);

  const [selectedProdId, setSelectedProdId] = useState<number>(1);
  const [selectedWhId, setSelectedWhId] = useState<number>(1);
  const [demandMult, setDemandMult] = useState<number>(1.0);
  const [leadTimeDelta, setLeadTimeDelta] = useState<number>(0);
  const [serviceLevel, setServiceLevel] = useState<number>(0.95);
  const [simResult, setSimResult] = useState<OptimizeSimResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadRecommendations = useCallback(async () => {
    try {
      const res = await api.get<{
        items: Recommendation[];
        total_potential_savings: number;
        products: Array<{ id: number; sku: string; name: string }>;
        warehouses: Array<{ id: number; code: string; name: string }>;
      }>("/api/replenishment/recommendations");
      setRecs(res.items);
      setTotalSavings(res.total_potential_savings);
      setProducts(res.products);
      setWarehouses(res.warehouses);
      if (res.products.length && !selectedProdId) setSelectedProdId(res.products[0].id);
      if (res.warehouses.length && !selectedWhId) setSelectedWhId(res.warehouses[0].id);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load replenishment engine");
    }
  }, [selectedProdId, selectedWhId]);

  const runSimulation = useCallback(async () => {
    if (!selectedProdId || !selectedWhId) return;
    try {
      const res = await api.post<OptimizeSimResponse>("/api/replenishment/optimize", {
        product_id: selectedProdId,
        warehouse_id: selectedWhId,
        demand_multiplier: demandMult,
        lead_time_delta_days: leadTimeDelta,
        service_level_target: serviceLevel,
        holding_cost_multiplier: 1.0,
      });
      setSimResult(res);
    } catch (err: unknown) {
      showToast(err instanceof Error ? err.message : "Simulation failed", "error");
    }
  }, [selectedProdId, selectedWhId, demandMult, leadTimeDelta, serviceLevel, showToast]);

  useEffect(() => {
    void loadRecommendations();
  }, [loadRecommendations]);

  useEffect(() => {
    void runSimulation();
  }, [runSimulation]);

  const handleAction = async (id: number, status: "Approved" | "Dismissed") => {
    try {
      await api.patch(`/api/replenishment/recommendations/${id}`, { status });
      showToast(`Order recommendation marked ${status}`, "success");
      await loadRecommendations();
    } catch (err: unknown) {
      showToast(err instanceof Error ? err.message : "Action failed", "error");
    }
  };

  if (error) return <ErrorBanner message={error} onRetry={loadRecommendations} />;

  return (
    <div className="space-y-6">
      {/* Interactive What-If Scenario Simulator */}
      <Card
        title="SciPy Replenishment & What-If Scenario Simulator"
        subtitle="Optimize Safety Stock, Reorder Point (ROP), and Economic Order Quantity (EOQ) under demand & lead-time shocks"
      >
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <div className="lg:col-span-4 space-y-4">
            <div>
              <label className="block text-[11px] font-medium text-slate-400 mb-1">Product SKU</label>
              <select
                value={selectedProdId}
                onChange={(e) => setSelectedProdId(Number(e.target.value))}
                className="w-full rounded-xl bg-slate-100 dark:bg-[#111C33] border border-slate-300 dark:border-slate-700 px-3 py-2 text-xs"
              >
                {products.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.sku} — {p.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-[11px] font-medium text-slate-400 mb-1">Warehouse Hub</label>
              <select
                value={selectedWhId}
                onChange={(e) => setSelectedWhId(Number(e.target.value))}
                className="w-full rounded-xl bg-slate-100 dark:bg-[#111C33] border border-slate-300 dark:border-slate-700 px-3 py-2 text-xs"
              >
                {warehouses.map((w) => (
                  <option key={w.id} value={w.id}>
                    {w.code} — {w.name}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <div className="flex justify-between text-xs mb-1">
                <span className="text-slate-400">Demand Shock Scenario</span>
                <span className="font-mono font-semibold text-blue-400">{Math.round((demandMult - 1) * 100)}%</span>
              </div>
              <input
                type="range"
                min={0.5}
                max={2.0}
                step={0.05}
                value={demandMult}
                onChange={(e) => setDemandMult(Number(e.target.value))}
                className="w-full accent-blue-500"
              />
            </div>

            <div>
              <div className="flex justify-between text-xs mb-1">
                <span className="text-slate-400">Supplier Lead-Time Delta</span>
                <span className="font-mono font-semibold text-amber-400">
                  {leadTimeDelta >= 0 ? `+${leadTimeDelta}` : leadTimeDelta} days
                </span>
              </div>
              <input
                type="range"
                min={-3}
                max={14}
                step={1}
                value={leadTimeDelta}
                onChange={(e) => setLeadTimeDelta(Number(e.target.value))}
                className="w-full accent-amber-500"
              />
            </div>

            <div>
              <div className="flex justify-between text-xs mb-1">
                <span className="text-slate-400">Target Service Level (SLA)</span>
                <span className="font-mono font-semibold text-emerald-400">{(serviceLevel * 100).toFixed(1)}%</span>
              </div>
              <input
                type="range"
                min={0.85}
                max={0.995}
                step={0.005}
                value={serviceLevel}
                onChange={(e) => setServiceLevel(Number(e.target.value))}
                className="w-full accent-emerald-500"
              />
            </div>
          </div>

          <div className="lg:col-span-8 space-y-4">
            {simResult && (
              <>
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                  <KpiCard label="Recommended Order" value={`${simResult.recommended_order_qty}`} sublabel={`Current: ${simResult.current_stock} units`} icon={<Sliders className="w-4 h-4" />} accent="blue" />
                  <KpiCard label="Optimal EOQ" value={`${simResult.eoq}`} sublabel={`Optimal ceiling: ${simResult.optimal_stock}`} icon={<Sliders className="w-4 h-4" />} accent="cyan" />
                  <KpiCard label="ROP / Safety Stock" value={`${simResult.reorder_point} / ${simResult.safety_stock}`} sublabel={`${simResult.effective_lead_time_days}d lead time`} icon={<Sliders className="w-4 h-4" />} accent="amber" />
                  <KpiCard label="Annual Cost Savings" value={`$${simResult.potential_savings.toLocaleString()}`} sublabel={`vs static policy ($${simResult.baseline_policy_cost.toLocaleString()})`} icon={<Sliders className="w-4 h-4" />} accent="emerald" />
                </div>

                <div className="p-3 rounded-xl bg-slate-100 dark:bg-[#111C33] border border-slate-200 dark:border-slate-800 text-xs flex items-center justify-between gap-3">
                  <span>{simResult.reason}</span>
                  <StatusBadge value={simResult.urgency} />
                </div>

                <div className="h-56">
                  <ResponsiveContainer>
                    <LineChart data={simResult.cost_curve}>
                      <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
                      <XAxis dataKey="order_qty" tick={{ fill: "#94A3B8", fontSize: 11 }} label={{ value: "Order Batch Quantity (Q)", position: "insideBottom", offset: -2, fill: "#94A3B8", fontSize: 10 }} />
                      <YAxis tick={{ fill: "#94A3B8", fontSize: 11 }} tickFormatter={(v) => `$${v}`} />
                      <Tooltip contentStyle={{ backgroundColor: "#0D1526", border: "1px solid rgba(148,163,184,0.2)", borderRadius: 10 }} />
                      <Line type="monotone" dataKey="total_cost" stroke="#3B82F6" strokeWidth={2.5} name="Total Policy Cost" dot={false} />
                      <Line type="monotone" dataKey="holding_cost" stroke="#10B981" strokeWidth={1.8} name="Holding Cost" dot={false} />
                      <Line type="monotone" dataKey="ordering_cost" stroke="#F59E0B" strokeWidth={1.8} name="Ordering Cost" dot={false} />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              </>
            )}
          </div>
        </div>
      </Card>

      {/* Automated Reorder Recommendations */}
      <Card
        title="Automated AI Purchase Order Recommendations"
        subtitle={`Total modeled annual optimization opportunity: $${totalSavings.toLocaleString()}`}
      >
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-200 dark:border-slate-800 text-slate-400">
                <th className="pb-2.5">SKU / Product</th>
                <th className="pb-2.5">Hub</th>
                <th className="pb-2.5 text-right">Stock / ROP</th>
                <th className="pb-2.5 text-right">Order Qty</th>
                <th className="pb-2.5 text-right">EOQ</th>
                <th className="pb-2.5 text-right">Annual Savings</th>
                <th className="pb-2.5">Urgency</th>
                <th className="pb-2.5">Status</th>
                <th className="pb-2.5 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800/70">
              {recs.slice(0, 20).map((r) => (
                <tr key={r.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/30">
                  <td className="py-3">
                    <div className="font-mono font-semibold text-blue-500">{r.sku}</div>
                    <div className="text-slate-700 dark:text-slate-200 font-medium">{r.product_name}</div>
                  </td>
                  <td className="py-3 font-mono">{r.warehouse_code}</td>
                  <td className="py-3 text-right font-mono tabular-nums">
                    {r.current_stock} / {r.reorder_point}
                  </td>
                  <td className="py-3 text-right font-mono font-bold text-cyan-400 tabular-nums">{r.recommended_order_qty}</td>
                  <td className="py-3 text-right font-mono tabular-nums">{r.eoq}</td>
                  <td className="py-3 text-right font-mono font-semibold text-emerald-400 tabular-nums">
                    ${r.potential_savings.toLocaleString()}
                  </td>
                  <td className="py-3">
                    <StatusBadge value={r.urgency} />
                  </td>
                  <td className="py-3">
                    <StatusBadge value={r.status} />
                  </td>
                  <td className="py-3 text-right">
                    {r.status === "Pending" ? (
                      <div className="inline-flex gap-1.5">
                        <button
                          onClick={() => handleAction(r.id, "Approved")}
                          className="p-1.5 rounded-lg bg-emerald-500/15 hover:bg-emerald-500/25 text-emerald-400"
                          title="Approve Order"
                        >
                          <Check className="w-3.5 h-3.5" />
                        </button>
                        <button
                          onClick={() => handleAction(r.id, "Dismissed")}
                          className="p-1.5 rounded-lg bg-slate-500/15 hover:bg-slate-500/25 text-slate-400"
                          title="Dismiss"
                        >
                          <X className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    ) : (
                      <span className="text-slate-500">Processed</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
};
