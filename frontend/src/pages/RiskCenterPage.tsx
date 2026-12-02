import React, { useEffect, useState } from "react";
import { ShieldAlert } from "lucide-react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Card, ErrorBanner, KpiCard, SkeletonGrid, StatusBadge } from "../components/ui/Primitives";
import { api } from "../lib/api";

interface RiskPayload {
  overall_risk_index: number;
  dimensions: Array<{ dimension: string; score: number }>;
  supplier_performance: Array<{
    id: number;
    name: string;
    code: string;
    country: string;
    reliability_score: number;
    avg_lead_time_days: number;
    lead_time_std_days: number;
    on_time_rate: number;
    defect_rate: number;
    risk_score: number;
  }>;
  regional_risk: Array<{ region: string; shipment_count: number; avg_delay_probability: number; risk_score: number }>;
  inventory_risks: Array<{
    id: number;
    sku: string;
    product_name: string;
    warehouse_code: string;
    quantity_on_hand: number;
    stockout_probability: number;
    risk_score: number;
    risk_level: string;
  }>;
  shipment_risks: Array<{
    id: number;
    tracking_number: string;
    origin_code: string;
    destination: string;
    carrier: string;
    delay_probability: number;
    risk_level: string;
    status: string;
  }>;
}

export const RiskCenterPage: React.FC = () => {
  const [data, setData] = useState<RiskPayload | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setError(null);
    try {
      const res = await api.get<RiskPayload>("/api/analytics/risk");
      setData(res);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load risk analytics");
    }
  };

  useEffect(() => {
    void load();
  }, []);

  if (error) return <ErrorBanner message={error} onRetry={load} />;
  if (!data) return <SkeletonGrid count={4} />;

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <KpiCard label="Composite Risk Index" value={`${data.overall_risk_index} / 100`} icon={<ShieldAlert className="w-4 h-4" />} accent={data.overall_risk_index > 45 ? "amber" : "emerald"} />
        {data.dimensions.map((d) => (
          <KpiCard key={d.dimension} label={d.dimension} value={`${d.score}%`} icon={<ShieldAlert className="w-4 h-4" />} accent={d.score > 40 ? "red" : "blue"} />
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card title="Supplier Performance & Lead-Time Risk" subtitle="Reliability score, lead-time standard deviation, and defect rates">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-200 dark:border-slate-800 text-slate-400">
                  <th className="pb-2.5">Supplier</th>
                  <th className="pb-2.5">Country</th>
                  <th className="pb-2.5 text-right">On-Time</th>
                  <th className="pb-2.5 text-right">Lead Time</th>
                  <th className="pb-2.5 text-right">Defect</th>
                  <th className="pb-2.5 text-right">Risk Score</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800/70">
                {data.supplier_performance.map((s) => (
                  <tr key={s.id}>
                    <td className="py-2.5 font-medium text-slate-900 dark:text-slate-100">{s.name}</td>
                    <td className="py-2.5 text-slate-400">{s.country}</td>
                    <td className="py-2.5 text-right font-mono">{s.on_time_rate}%</td>
                    <td className="py-2.5 text-right font-mono">
                      {s.avg_lead_time_days}d ±{s.lead_time_std_days}d
                    </td>
                    <td className="py-2.5 text-right font-mono">{s.defect_rate}%</td>
                    <td className="py-2.5 text-right font-mono font-semibold text-amber-400">{s.risk_score}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>

        <Card title="Regional Logistics Delay Exposure" subtitle="Average ML-predicted delay risk (%) by destination corridor">
          <div className="h-64">
            <ResponsiveContainer>
              <BarChart data={data.regional_risk}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
                <XAxis dataKey="region" tick={{ fill: "#94A3B8", fontSize: 11 }} />
                <YAxis tick={{ fill: "#94A3B8", fontSize: 11 }} />
                <Tooltip contentStyle={{ backgroundColor: "#0D1526", border: "1px solid rgba(148,163,184,0.2)", borderRadius: 10 }} />
                <Bar dataKey="risk_score" name="Delay Risk Score (%)" fill="#F59E0B" radius={[8, 8, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card title="Top Inventory Shortage Exposures">
          <div className="space-y-2.5">
            {data.inventory_risks.slice(0, 6).map((r) => (
              <div key={r.id} className="p-2.5 rounded-xl border border-slate-200 dark:border-slate-800 flex items-center justify-between text-xs">
                <div>
                  <span className="font-mono font-semibold text-blue-400">{r.sku}</span> ({r.warehouse_code}) — {r.product_name}
                </div>
                <div className="flex items-center gap-2">
                  <span className="font-mono">{(r.stockout_probability * 100).toFixed(0)}%</span>
                  <StatusBadge value={r.risk_level} />
                </div>
              </div>
            ))}
          </div>
        </Card>

        <Card title="Top Logistics Delay Exposures">
          <div className="space-y-2.5">
            {data.shipment_risks.slice(0, 6).map((s) => (
              <div key={s.id} className="p-2.5 rounded-xl border border-slate-200 dark:border-slate-800 flex items-center justify-between text-xs">
                <div>
                  <span className="font-mono font-semibold text-cyan-400">{s.tracking_number}</span> ({s.origin_code} &rarr; {s.destination})
                </div>
                <div className="flex items-center gap-2">
                  <span className="font-mono">{(s.delay_probability * 100).toFixed(0)}%</span>
                  <StatusBadge value={s.risk_level} />
                </div>
              </div>
            ))}
          </div>
        </Card>
      </div>
    </div>
  );
};
