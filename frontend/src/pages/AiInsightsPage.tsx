import React, { useEffect, useState } from "react";
import { Sparkles } from "lucide-react";
import { Card, ErrorBanner, ShapBarChart, SkeletonGrid, StatusBadge } from "../components/ui/Primitives";
import { api } from "../lib/api";
import type { ShapFeatureItem } from "../types";

interface AiInsightsPayload {
  insights: Array<{
    id: string;
    domain: string;
    severity: string;
    title: string;
    summary: string;
    recommended_action: string;
    estimated_impact: string;
    confidence: number;
  }>;
  explainability: {
    demand_shap: ShapFeatureItem[];
    inventory_shap: ShapFeatureItem[];
    delivery_shap: ShapFeatureItem[];
  };
}

export const AiInsightsPage: React.FC = () => {
  const [data, setData] = useState<AiInsightsPayload | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setError(null);
    try {
      const res = await api.get<AiInsightsPayload>("/api/ai/insights");
      setData(res);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load AI insights");
    }
  };

  useEffect(() => {
    void load();
  }, []);

  if (error) return <ErrorBanner message={error} onRetry={load} />;
  if (!data) return <SkeletonGrid count={4} />;

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {data.insights.map((ins) => (
          <Card key={ins.id}>
            <div className="flex items-center justify-between gap-2 mb-2">
              <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-blue-400">
                <Sparkles className="w-4 h-4" /> {ins.domain}
              </span>
              <div className="flex items-center gap-2">
                <span className="text-[11px] font-mono text-slate-400">Conf: {(ins.confidence * 100).toFixed(0)}%</span>
                <StatusBadge value={ins.severity} />
              </div>
            </div>
            <h3 className="font-display text-sm font-bold text-slate-900 dark:text-white">{ins.title}</h3>
            <p className="text-xs text-slate-600 dark:text-slate-300 mt-1.5 leading-relaxed">{ins.summary}</p>
            <div className="mt-3 p-3 rounded-xl bg-slate-100 dark:bg-[#111C33] border border-slate-200 dark:border-slate-800 text-xs">
              <div className="text-[11px] font-semibold text-slate-400 uppercase tracking-wider">Recommended Action</div>
              <div className="mt-0.5 text-slate-800 dark:text-slate-100">{ins.recommended_action}</div>
              <div className="mt-1.5 font-semibold text-emerald-400">{ins.estimated_impact}</div>
            </div>
          </Card>
        ))}
      </div>

      {/* Explainable AI Global SHAP Summary Plots */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
        <Card title="SHAP Global Drivers: Demand" subtitle="Feature contribution (%) to XGBoost demand forecasts">
          <ShapBarChart items={data.explainability.demand_shap} mode="global" height={270} />
        </Card>
        <Card title="SHAP Global Drivers: Stockouts" subtitle="Feature contribution (%) to inventory shortage predictions">
          <ShapBarChart items={data.explainability.inventory_shap} mode="global" height={270} />
        </Card>
        <Card title="SHAP Global Drivers: Delivery Delay" subtitle="Feature contribution (%) to shipment late-delivery risk">
          <ShapBarChart items={data.explainability.delivery_shap} mode="global" height={270} />
        </Card>
      </div>
    </div>
  );
};
