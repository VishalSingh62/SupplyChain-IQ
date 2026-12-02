import React, { useCallback, useEffect, useState } from "react";
import { Cpu, RefreshCw } from "lucide-react";
import { Card, ErrorBanner, ShapBarChart, SkeletonGrid, StatusBadge } from "../components/ui/Primitives";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { api } from "../lib/api";
import type { ShapFeatureItem } from "../types";

interface ModelPerfRow {
  id: number;
  model_key: string;
  model_name: string;
  task_type: "regression" | "classification";
  algorithm: string;
  is_best: boolean;
  training_status: string;
  dataset_source: string;
  sample_count: number;
  mae: number | null;
  rmse: number | null;
  mape: number | null;
  r2_score: number | null;
  accuracy: number | null;
  precision_score: number | null;
  recall_score: number | null;
  f1_score: number | null;
  roc_auc: number | null;
  feature_importance: ShapFeatureItem[];
  training_duration_sec: number;
  last_trained_at: string;
}

export const ModelPerformancePage: React.FC = () => {
  const { isAdmin } = useAuth();
  const { showToast } = useToast();
  const [data, setData] = useState<{
    regression_models: ModelPerfRow[];
    classification_models: ModelPerfRow[];
  } | null>(null);
  const [selectedModel, setSelectedModel] = useState<ModelPerfRow | null>(null);
  const [retraining, setRetraining] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      const res = await api.get<{ regression_models: ModelPerfRow[]; classification_models: ModelPerfRow[] }>("/api/models/performance");
      setData(res);
      const first = res.regression_models.find((m) => m.is_best) || res.regression_models[0] || res.classification_models[0];
      if (first) setSelectedModel(first);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load model metrics");
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const handleRetrainAll = async () => {
    setRetraining(true);
    try {
      await api.post("/api/models/retrain-all");
      showToast("All ML models retrained and artifacts refreshed", "success");
      await load();
    } catch (err: unknown) {
      showToast(err instanceof Error ? err.message : "Retraining failed", "error");
    } finally {
      setRetraining(false);
    }
  };

  if (error) return <ErrorBanner message={error} onRetry={load} />;
  if (!data) return <SkeletonGrid count={4} />;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-xs text-slate-400">
          Validation benchmarks on chronological holdouts. Regression and classification metrics are evaluated separately.
        </p>
        {isAdmin && (
          <button
            onClick={handleRetrainAll}
            disabled={retraining}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-white text-xs font-semibold transition"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${retraining ? "animate-spin" : ""}`} />
            {retraining ? "Retraining Pipeline..." : "Retrain All ML Models"}
          </button>
        )}
      </div>

      {/* Regression Models Table */}
      <Card
        title="Demand Forecasting Models (Regression Metrics)"
        subtitle="Evaluated via MAE, RMSE, MAPE, and R² on chronological validation window"
      >
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-200 dark:border-slate-800 text-slate-400">
                <th className="pb-2.5">Model Name</th>
                <th className="pb-2.5">Algorithm</th>
                <th className="pb-2.5">Status</th>
                <th className="pb-2.5 text-right">MAE</th>
                <th className="pb-2.5 text-right">RMSE</th>
                <th className="pb-2.5 text-right">MAPE</th>
                <th className="pb-2.5 text-right">R²</th>
                <th className="pb-2.5 text-right">Samples</th>
                <th className="pb-2.5 text-right">Last Trained</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800/70">
              {data.regression_models.map((m) => (
                <tr
                  key={m.model_key}
                  onClick={() => setSelectedModel(m)}
                  className={`cursor-pointer transition ${
                    selectedModel?.model_key === m.model_key ? "bg-blue-500/10" : "hover:bg-slate-50 dark:hover:bg-slate-800/30"
                  }`}
                >
                  <td className="py-3 font-medium text-slate-900 dark:text-slate-100">
                    {m.model_name} {m.is_best && <span className="ml-1.5 text-[10px] text-emerald-400 font-bold">★ BEST</span>}
                  </td>
                  <td className="py-3 text-blue-400 font-mono">{m.algorithm}</td>
                  <td className="py-3">
                    <StatusBadge value={m.training_status} />
                  </td>
                  <td className="py-3 text-right font-mono">{m.mae ?? "—"}</td>
                  <td className="py-3 text-right font-mono">{m.rmse ?? "—"}</td>
                  <td className="py-3 text-right font-mono">{m.mape != null ? `${m.mape}%` : "—"}</td>
                  <td className="py-3 text-right font-mono">{m.r2_score ?? "—"}</td>
                  <td className="py-3 text-right font-mono">{m.sample_count.toLocaleString()}</td>
                  <td className="py-3 text-right font-mono text-slate-400">{m.last_trained_at.slice(0, 16).replace("T", " ")}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      {/* Classification Models Table */}
      <Card
        title="Inventory Shortage & Delivery Delay Models (Classification Metrics)"
        subtitle="Evaluated via Accuracy, Precision, Recall, F1 Score, and ROC-AUC"
      >
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-200 dark:border-slate-800 text-slate-400">
                <th className="pb-2.5">Model Name</th>
                <th className="pb-2.5">Algorithm</th>
                <th className="pb-2.5">Status</th>
                <th className="pb-2.5 text-right">Accuracy</th>
                <th className="pb-2.5 text-right">Precision</th>
                <th className="pb-2.5 text-right">Recall</th>
                <th className="pb-2.5 text-right">F1 Score</th>
                <th className="pb-2.5 text-right">ROC-AUC</th>
                <th className="pb-2.5 text-right">Last Trained</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800/70">
              {data.classification_models.map((m) => (
                <tr
                  key={m.model_key}
                  onClick={() => setSelectedModel(m)}
                  className={`cursor-pointer transition ${
                    selectedModel?.model_key === m.model_key ? "bg-blue-500/10" : "hover:bg-slate-50 dark:hover:bg-slate-800/30"
                  }`}
                >
                  <td className="py-3 font-medium text-slate-900 dark:text-slate-100">
                    {m.model_name} {m.is_best && <span className="ml-1.5 text-[10px] text-emerald-400 font-bold">★ BEST</span>}
                  </td>
                  <td className="py-3 text-cyan-400 font-mono">{m.algorithm}</td>
                  <td className="py-3">
                    <StatusBadge value={m.training_status} />
                  </td>
                  <td className="py-3 text-right font-mono">{m.accuracy != null ? `${(m.accuracy * 100).toFixed(1)}%` : "—"}</td>
                  <td className="py-3 text-right font-mono">{m.precision_score != null ? `${(m.precision_score * 100).toFixed(1)}%` : "—"}</td>
                  <td className="py-3 text-right font-mono">{m.recall_score != null ? `${(m.recall_score * 100).toFixed(1)}%` : "—"}</td>
                  <td className="py-3 text-right font-mono font-semibold text-emerald-400">{m.f1_score != null ? `${(m.f1_score * 100).toFixed(1)}%` : "—"}</td>
                  <td className="py-3 text-right font-mono">{m.roc_auc != null ? m.roc_auc.toFixed(3) : "—"}</td>
                  <td className="py-3 text-right font-mono text-slate-400">{m.last_trained_at.slice(0, 16).replace("T", " ")}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      {/* Feature Importance for Selected Model */}
      {selectedModel && (
        <Card
          title={`SHAP Feature Importance — ${selectedModel.model_name}`}
          subtitle={`Dataset: ${selectedModel.dataset_source} • Training duration: ${selectedModel.training_duration_sec}s`}
          action={<Cpu className="w-4 h-4 text-blue-400" />}
        >
          <ShapBarChart items={selectedModel.feature_importance} mode="global" height={250} />
        </Card>
      )}
    </div>
  );
};
