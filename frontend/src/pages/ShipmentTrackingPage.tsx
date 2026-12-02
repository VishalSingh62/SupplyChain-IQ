import React, { useCallback, useEffect, useState } from "react";
import { MapPin, Search } from "lucide-react";
import { LogisticsMap } from "../components/map/LogisticsMap";
import { Card, EmptyState, ErrorBanner, StatusBadge } from "../components/ui/Primitives";
import { api } from "../lib/api";

interface ShipmentRow {
  id: number;
  tracking_number: string;
  order_number: string;
  order_priority: string;
  origin_warehouse_code: string;
  origin_warehouse_name: string;
  origin_lat: number;
  origin_lng: number;
  destination_city: string;
  destination_country: string;
  destination_region: string;
  destination_lat: number;
  destination_lng: number;
  distance_km: number;
  carrier: string;
  shipping_mode: string;
  scheduled_days: number;
  actual_days: number | null;
  status: string;
  delay_probability: number;
  predicted_status: string;
  risk_level: string;
  is_simulated: boolean;
}

interface ShipmentsPayload {
  items: ShipmentRow[];
  warehouses: Array<{
    id: number;
    name: string;
    code: string;
    region: string;
    city: string;
    country: string;
    latitude: number;
    longitude: number;
    utilization_pct: number;
  }>;
  filters: { carriers: string[]; regions: string[] };
  pagination: { page: number; page_size: number; total: number };
  tracking_note: string;
}

export const ShipmentTrackingPage: React.FC = () => {
  const [data, setData] = useState<ShipmentsPayload | null>(null);
  const [status, setStatus] = useState("");
  const [carrier, setCarrier] = useState("");
  const [region, setRegion] = useState("");
  const [riskLevel, setRiskLevel] = useState("");
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadShipments = useCallback(async () => {
    setError(null);
    try {
      const params = new URLSearchParams({ page: String(page), page_size: "30" });
      if (status) params.set("status", status);
      if (carrier) params.set("carrier", carrier);
      if (region) params.set("region", region);
      if (riskLevel) params.set("risk_level", riskLevel);
      if (search.trim()) params.set("search", search.trim());
      const res = await api.get<ShipmentsPayload>(`/api/shipments?${params.toString()}`);
      setData(res);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load shipments");
    }
  }, [page, status, carrier, region, riskLevel, search]);

  useEffect(() => {
    void loadShipments();
  }, [loadShipments]);

  if (error && !data) return <ErrorBanner message={error} onRetry={loadShipments} />;
  if (!data) return <div className="h-96 rounded-2xl bg-slate-800/40 animate-pulse" />;

  return (
    <div className="space-y-6">
      {/* Filters */}
      <Card>
        <div className="flex flex-wrap items-center justify-between gap-3 mb-3">
          <div className="flex items-center gap-2 text-xs text-slate-400">
            <MapPin className="w-4 h-4 text-blue-400" />
            <span>{data.tracking_note}</span>
          </div>
          <span className="text-[11px] font-mono text-cyan-400">
            Showing {data.items.length} / {data.pagination.total} shipments
          </span>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
          <div className="relative">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
            <input
              type="text"
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setPage(1);
              }}
              placeholder="Tracking # or city..."
              className="w-full pl-9 pr-3 py-2 rounded-xl bg-slate-100 dark:bg-[#111C33] border border-slate-300 dark:border-slate-700 text-xs"
            />
          </div>
          <select
            value={status}
            onChange={(e) => {
              setStatus(e.target.value);
              setPage(1);
            }}
            className="rounded-xl bg-slate-100 dark:bg-[#111C33] border border-slate-300 dark:border-slate-700 px-3 py-2 text-xs"
          >
            <option value="">All Statuses</option>
            <option value="In Transit">In Transit</option>
            <option value="At Risk">At Risk</option>
            <option value="Delayed">Delayed</option>
            <option value="Delivered">Delivered</option>
            <option value="Preparing">Preparing</option>
          </select>
          <select
            value={carrier}
            onChange={(e) => {
              setCarrier(e.target.value);
              setPage(1);
            }}
            className="rounded-xl bg-slate-100 dark:bg-[#111C33] border border-slate-300 dark:border-slate-700 px-3 py-2 text-xs"
          >
            <option value="">All Carriers</option>
            {data.filters.carriers.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
          <select
            value={region}
            onChange={(e) => {
              setRegion(e.target.value);
              setPage(1);
            }}
            className="rounded-xl bg-slate-100 dark:bg-[#111C33] border border-slate-300 dark:border-slate-700 px-3 py-2 text-xs"
          >
            <option value="">All Regions</option>
            {data.filters.regions.map((r) => (
              <option key={r} value={r}>
                {r}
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
      </Card>

      {/* Interactive Leaflet Map */}
      <Card
        title="Global Logistics Control Map (OpenStreetMap)"
        subtitle="Blue hubs: Warehouses • Dashed Amber/Red lanes: At-Risk & Delayed Deliveries • Emerald: Delivered"
      >
        <LogisticsMap
          warehouses={data.warehouses}
          shipments={data.items}
          selectedShipmentId={selectedId}
          onSelectShipment={(id) => setSelectedId(id)}
        />
      </Card>

      {/* Shipment Roster */}
      <Card title="Shipment Execution & Risk Feed">
        {data.items.length === 0 ? (
          <EmptyState title="No shipments match filters" description="Broaden your carrier, region, or risk filters." />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-200 dark:border-slate-800 text-slate-400">
                  <th className="pb-2.5">Tracking ID</th>
                  <th className="pb-2.5">Route</th>
                  <th className="pb-2.5">Carrier / Mode</th>
                  <th className="pb-2.5 text-right">Distance</th>
                  <th className="pb-2.5 text-right">Scheduled</th>
                  <th className="pb-2.5 text-right">Delay Prob</th>
                  <th className="pb-2.5">Risk</th>
                  <th className="pb-2.5">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800/70">
                {data.items.map((s) => (
                  <tr
                    key={s.id}
                    onClick={() => setSelectedId(s.id)}
                    className={`cursor-pointer transition ${
                      selectedId === s.id ? "bg-blue-500/10" : "hover:bg-slate-50 dark:hover:bg-slate-800/30"
                    }`}
                  >
                    <td className="py-2.5 font-mono font-semibold text-blue-500">{s.tracking_number}</td>
                    <td className="py-2.5">
                      {s.origin_warehouse_code} &rarr; {s.destination_city}, {s.destination_country}
                    </td>
                    <td className="py-2.5">
                      {s.carrier} <span className="text-slate-400">({s.shipping_mode})</span>
                    </td>
                    <td className="py-2.5 text-right font-mono tabular-nums">{s.distance_km.toLocaleString()} km</td>
                    <td className="py-2.5 text-right font-mono tabular-nums">{s.scheduled_days}d</td>
                    <td className="py-2.5 text-right font-mono font-semibold tabular-nums">
                      {(s.delay_probability * 100).toFixed(1)}%
                    </td>
                    <td className="py-2.5">
                      <StatusBadge value={s.risk_level} />
                    </td>
                    <td className="py-2.5">
                      <StatusBadge value={s.status} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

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
    </div>
  );
};
