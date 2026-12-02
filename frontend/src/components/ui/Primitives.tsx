import React from "react";
import { AlertTriangle, Inbox, RefreshCw } from "lucide-react";
import { Bar, BarChart, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { ShapFeatureItem } from "../../types";

export const Card: React.FC<{
  children: React.ReactNode;
  className?: string;
  title?: string;
  subtitle?: string;
  action?: React.ReactNode;
}> = ({ children, className = "", title, subtitle, action }) => (
  <div
    className={`rounded-2xl bg-white dark:bg-[#0D1526] border border-slate-200/80 dark:border-slate-800/90 shadow-sm dark:shadow-card p-5 ${className}`}
  >
    {(title || action) && (
      <div className="flex items-start justify-between gap-3 mb-4">
        <div>
          {title && <h3 className="font-display text-sm font-semibold text-slate-900 dark:text-slate-100">{title}</h3>}
          {subtitle && <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">{subtitle}</p>}
        </div>
        {action && <div className="shrink-0">{action}</div>}
      </div>
    )}
    {children}
  </div>
);

export const KpiCard: React.FC<{
  label: string;
  value: string;
  sublabel?: string;
  icon: React.ReactNode;
  accent?: "blue" | "emerald" | "amber" | "red" | "cyan";
  badge?: string;
}> = ({ label, value, sublabel, icon, accent = "blue", badge }) => {
  const accentClasses = {
    blue: "bg-blue-500/10 text-blue-500 dark:text-blue-400 border-blue-500/20",
    cyan: "bg-cyan-500/10 text-cyan-600 dark:text-cyan-400 border-cyan-500/20",
    emerald: "bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border-emerald-500/20",
    amber: "bg-amber-500/10 text-amber-600 dark:text-amber-400 border-amber-500/20",
    red: "bg-red-500/10 text-red-600 dark:text-red-400 border-red-500/20",
  }[accent];

  return (
    <div className="rounded-2xl bg-white dark:bg-[#0D1526] border border-slate-200/80 dark:border-slate-800/90 p-4 shadow-sm dark:shadow-card hover:border-blue-500/40 transition-colors">
      <div className="flex items-center justify-between gap-2">
        <span className="text-xs font-medium text-slate-500 dark:text-slate-400">{label}</span>
        <div className={`w-8 h-8 rounded-xl border flex items-center justify-center ${accentClasses}`}>{icon}</div>
      </div>
      <div className="mt-2.5 flex items-baseline justify-between gap-2">
        <span className="font-display text-2xl font-bold tracking-tight text-slate-900 dark:text-white tabular-nums">
          {value}
        </span>
        {badge && (
          <span className={`text-[11px] font-medium px-2 py-0.5 rounded-full border ${accentClasses}`}>{badge}</span>
        )}
      </div>
      {sublabel && <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-1.5">{sublabel}</p>}
    </div>
  );
};

export const StatusBadge: React.FC<{ value: string }> = ({ value }) => {
  const normalized = value.toLowerCase();
  let cls = "bg-slate-500/10 text-slate-400 border-slate-500/25";
  if (["critical", "delayed", "failed"].includes(normalized)) {
    cls = "bg-red-500/10 text-red-600 dark:text-red-400 border-red-500/25";
  } else if (["high", "at risk", "low stock", "warning"].includes(normalized)) {
    cls = "bg-amber-500/10 text-amber-600 dark:text-amber-400 border-amber-500/25";
  } else if (["healthy", "delivered", "on-time", "low", "approved", "trained"].includes(normalized)) {
    cls = "bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border-emerald-500/25";
  } else if (["in transit", "medium", "overstocked", "pending", "preparing", "info"].includes(normalized)) {
    cls = "bg-blue-500/10 text-blue-600 dark:text-blue-400 border-blue-500/25";
  }
  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-[11px] font-medium border ${cls}`}>
      {value}
    </span>
  );
};

export const SkeletonGrid: React.FC<{ count?: number }> = ({ count = 4 }) => (
  <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
    {Array.from({ length: count }).map((_, i) => (
      <div
        key={i}
        className="h-28 rounded-2xl bg-slate-200/70 dark:bg-slate-800/50 animate-pulse border border-slate-300/40 dark:border-slate-800"
      />
    ))}
  </div>
);

export const ErrorBanner: React.FC<{ message: string; onRetry?: () => void }> = ({ message, onRetry }) => (
  <div className="rounded-2xl border border-red-500/30 bg-red-500/10 p-5 flex items-center justify-between gap-4">
    <div className="flex items-center gap-3 text-red-600 dark:text-red-300">
      <AlertTriangle className="w-5 h-5 shrink-0" />
      <span className="text-sm font-medium">{message}</span>
    </div>
    {onRetry && (
      <button
        onClick={onRetry}
        className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-red-500/20 hover:bg-red-500/30 text-xs font-medium text-red-200 transition"
      >
        <RefreshCw className="w-3.5 h-3.5" /> Retry
      </button>
    )}
  </div>
);

export const EmptyState: React.FC<{ title: string; description: string }> = ({ title, description }) => (
  <div className="flex flex-col items-center justify-center py-12 text-center">
    <div className="w-12 h-12 rounded-2xl bg-slate-100 dark:bg-slate-800/80 flex items-center justify-center text-slate-400 mb-3">
      <Inbox className="w-6 h-6" />
    </div>
    <p className="text-sm font-semibold text-slate-800 dark:text-slate-200">{title}</p>
    <p className="text-xs text-slate-500 dark:text-slate-400 mt-1 max-w-sm">{description}</p>
  </div>
);

export const ShapBarChart: React.FC<{
  items: ShapFeatureItem[];
  mode?: "global" | "local";
  height?: number;
}> = ({ items, mode = "global", height = 260 }) => {
  if (!items || items.length === 0) {
    return <EmptyState title="No SHAP attributions" description="Train or select a model to inspect feature explanations." />;
  }
  const chartData = items.slice(0, 8).map((item) => ({
    name: item.label,
    value: mode === "local" ? Number((item.shap_value ?? 0).toFixed(4)) : Number((item.importance_pct ?? item.mean_abs_shap ?? 0).toFixed(2)),
    direction: item.direction || item.impact,
  }));

  return (
    <div style={{ width: "100%", height }}>
      <ResponsiveContainer>
        <BarChart data={chartData} layout="vertical" margin={{ top: 4, right: 20, left: 10, bottom: 4 }}>
          <XAxis type="number" tick={{ fill: "#94A3B8", fontSize: 11 }} axisLine={false} tickLine={false} />
          <YAxis
            type="category"
            dataKey="name"
            width={165}
            tick={{ fill: "#94A3B8", fontSize: 11 }}
            axisLine={false}
            tickLine={false}
          />
          <Tooltip
            contentStyle={{
              backgroundColor: "#0D1526",
              border: "1px solid rgba(148,163,184,0.2)",
              borderRadius: "10px",
              color: "#F8FAFC",
              fontSize: "12px",
            }}
          />
          <Bar dataKey="value" radius={[0, 6, 6, 0]}>
            {chartData.map((entry, idx) => {
              const isRiskUp = entry.direction === "increases_risk" || entry.direction === "positive" || entry.value > 0;
              const fill = mode === "local" ? (entry.value >= 0 ? "#F59E0B" : "#10B981") : isRiskUp ? "#3B82F6" : "#06B6D4";
              return <Cell key={idx} fill={fill} />;
            })}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
};
