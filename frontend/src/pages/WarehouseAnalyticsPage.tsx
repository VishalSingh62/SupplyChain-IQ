import React, { useEffect, useState } from "react";
import { Warehouse as WarehouseIcon } from "lucide-react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Card, ErrorBanner, KpiCard, SkeletonGrid } from "../components/ui/Primitives";
import { api } from "../lib/api";

interface WarehousePayload {
  warehouses: Array<{
    id: number;
    name: string;
    code: string;
    region: string;
    country: string;
    city: string;
    capacity_units: number;
    utilization_pct: number;
    operating_cost_per_day: number;
    on_time_dispatch_rate: number;
    total_units: number;
    inventory_value: number;
    inventory_turnover: number;
    at_risk_skus: number;
    overstocked_skus: number;
    total_shipments: number;
    avg_processing_hours: number;
    delayed_or_at_risk_shipments: number;
  }>;
  category_turnover: Array<{ category: string; inventory_value: number; turnover_ratio: number; sku_positions: number }>;
}

export const WarehouseAnalyticsPage: React.FC = () => {
  const [data, setData] = useState<WarehousePayload | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setError(null);
    try {
      const res = await api.get<WarehousePayload>("/api/analytics/warehouse");
      setData(res);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load warehouse analytics");
    }
  };

  useEffect(() => {
    void load();
  }, []);

  if (error) return <ErrorBanner message={error} onRetry={load} />;
  if (!data) return <SkeletonGrid count={4} />;

  const avgUtil = (data.warehouses.reduce((a, b) => a + b.utilization_pct, 0) / data.warehouses.length).toFixed(1);
  const avgDispatch = (data.warehouses.reduce((a, b) => a + b.on_time_dispatch_rate, 0) / data.warehouses.length).toFixed(1);
  const totalInv = data.warehouses.reduce((a, b) => a + b.inventory_value, 0);

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <KpiCard label="Global Fulfillment Hubs" value={String(data.warehouses.length)} icon={<WarehouseIcon className="w-4 h-4" />} accent="blue" />
        <KpiCard label="Mean Utilization" value={`${avgUtil}%`} icon={<WarehouseIcon className="w-4 h-4" />} accent="cyan" />
        <KpiCard label="Mean Dispatch SLA" value={`${avgDispatch}%`} sublabel={`$${(totalInv / 1_000_000).toFixed(2)}M stored`} icon={<WarehouseIcon className="w-4 h-4" />} accent="emerald" />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card title="Warehouse Utilization vs Dispatch SLA" subtitle="Capacity saturation (%) vs On-Time Dispatch (%)">
          <div className="h-72">
            <ResponsiveContainer>
              <BarChart data={data.warehouses}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
                <XAxis dataKey="code" tick={{ fill: "#94A3B8", fontSize: 11 }} />
                <YAxis domain={[0, 100]} tick={{ fill: "#94A3B8", fontSize: 11 }} />
                <Tooltip contentStyle={{ backgroundColor: "#0D1526", border: "1px solid rgba(148,163,184,0.2)", borderRadius: 10 }} />
                <Bar dataKey="utilization_pct" name="Utilization %" fill="#3B82F6" radius={[6, 6, 0, 0]} />
                <Bar dataKey="on_time_dispatch_rate" name="On-Time Dispatch %" fill="#10B981" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card title="Inventory Turnover by Category" subtitle="Annualized COGS / Average Inventory Value ratio">
          <div className="h-72">
            <ResponsiveContainer>
              <BarChart data={data.category_turnover} layout="vertical" margin={{ left: 20 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
                <XAxis type="number" tick={{ fill: "#94A3B8", fontSize: 11 }} />
                <YAxis type="category" dataKey="category" width={145} tick={{ fill: "#94A3B8", fontSize: 11 }} />
                <Tooltip contentStyle={{ backgroundColor: "#0D1526", border: "1px solid rgba(148,163,184,0.2)", borderRadius: 10 }} />
                <Bar dataKey="turnover_ratio" name="Turnover Ratio (x)" fill="#06B6D4" radius={[0, 6, 6, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      <Card title="Warehouse Comparison Scorecard">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-200 dark:border-slate-800 text-slate-400">
                <th className="pb-2.5">Hub</th>
                <th className="pb-2.5">Region</th>
                <th className="pb-2.5 text-right">Util %</th>
                <th className="pb-2.5 text-right">Dispatch SLA</th>
                <th className="pb-2.5 text-right">Inventory Value</th>
                <th className="pb-2.5 text-right">Turnover</th>
                <th className="pb-2.5 text-right">Avg Proc Hrs</th>
                <th className="pb-2.5 text-right">At-Risk SKUs</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800/70">
              {data.warehouses.map((w) => (
                <tr key={w.id}>
                  <td className="py-3 font-medium">
                    <span className="font-mono text-blue-400 mr-1.5">{w.code}</span> {w.name}
                  </td>
                  <td className="py-3 text-slate-400">{w.region}</td>
                  <td className="py-3 text-right font-mono">{w.utilization_pct}%</td>
                  <td className="py-3 text-right font-mono text-emerald-400">{w.on_time_dispatch_rate}%</td>
                  <td className="py-3 text-right font-mono">${w.inventory_value.toLocaleString()}</td>
                  <td className="py-3 text-right font-mono">{w.inventory_turnover}x</td>
                  <td className="py-3 text-right font-mono">{w.avg_processing_hours}h</td>
                  <td className="py-3 text-right font-mono text-amber-400">{w.at_risk_skus}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
};
