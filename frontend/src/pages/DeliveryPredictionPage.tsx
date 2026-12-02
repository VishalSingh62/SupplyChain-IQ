import React, { useEffect, useState } from "react";
import { Sparkles, Truck } from "lucide-react";
import { Card, KpiCard, ShapBarChart, StatusBadge } from "../components/ui/Primitives";
import { useToast } from "../context/ToastContext";
import { api } from "../lib/api";
import type { ShapFeatureItem } from "../types";

interface DelayPredictionResult {
  delay_probability: number;
  predicted_status: string;
  expected_delivery_days: number;
  risk_level: string;
  distance_km: number;
  model_used: string;
  contributing_factors: ShapFeatureItem[];
  business_explanation: string;
}

export const DeliveryPredictionPage: React.FC = () => {
  const { showToast } = useToast();
  const [warehouses, setWarehouses] = useState<Array<{ id: number; name: string; code: string }>>([]);
  const [carriers, setCarriers] = useState<string[]>(["DHL Global", "FedEx Freight", "Maersk Logistics", "UPS Supply Chain", "Kuehne+Nagel"]);
  const [atRiskShipments, setAtRiskShipments] = useState<
    Array<{ id: number; tracking_number: string; destination_city: string; carrier: string; delay_probability: number; risk_level: string; shipping_mode: string }>
  >([]);

  const [originWhId, setOriginWhId] = useState(1);
  const [destCity, setDestCity] = useState("London");
  const [destCountry, setDestCountry] = useState("United Kingdom");
  const [destRegion, setDestRegion] = useState("Europe");
  const [carrier, setCarrier] = useState("Maersk Logistics");
  const [shippingMode, setShippingMode] = useState("Standard Class");
  const [priority, setPriority] = useState("Medium");
  const [procHours, setProcHours] = useState(34);
  const [schedDays, setSchedDays] = useState(5);

  const [result, setResult] = useState<DelayPredictionResult | null>(null);
  const [predicting, setPredicting] = useState(false);

  useEffect(() => {
    const loadInit = async () => {
      try {
        const res = await api.get<{
          warehouses: Array<{ id: number; name: string; code: string }>;
          filters: { carriers: string[] };
          items: Array<{ id: number; tracking_number: string; destination_city: string; carrier: string; delay_probability: number; risk_level: string; shipping_mode: string }>;
        }>("/api/shipments?risk_level=High&page_size=8");
        setWarehouses(res.warehouses);
        if (res.filters.carriers.length) setCarriers(res.filters.carriers);
        setAtRiskShipments(res.items);
        if (res.warehouses.length) setOriginWhId(res.warehouses[0].id);
      } catch {
        // ignore initial load error
      }
    };
    void loadInit();
  }, []);

  const handlePredict = async (e: React.FormEvent) => {
    e.preventDefault();
    setPredicting(true);
    try {
      const pred = await api.post<DelayPredictionResult>("/api/shipments/predict-delay", {
        origin_warehouse_id: originWhId,
        destination_city: destCity,
        destination_country: destCountry,
        destination_region: destRegion,
        carrier,
        shipping_mode: shippingMode,
        order_priority: priority,
        processing_time_hours: procHours,
        scheduled_days: schedDays,
      });
      setResult(pred);
    } catch (err: unknown) {
      showToast(err instanceof Error ? err.message : "Prediction failed", "error");
    } finally {
      setPredicting(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Predictor Input Form */}
        <Card className="lg:col-span-5" title="ML Delivery Delay Simulator" subtitle="Evaluate transit risk before dispatch using trained XGBoost / RF / LogReg models">
          <form onSubmit={handlePredict} className="space-y-3.5 text-xs">
            <div>
              <label className="block text-slate-400 mb-1">Origin Warehouse</label>
              <select
                value={originWhId}
                onChange={(e) => setOriginWhId(Number(e.target.value))}
                className="w-full rounded-xl bg-slate-100 dark:bg-[#111C33] border border-slate-300 dark:border-slate-700 px-3 py-2"
              >
                {warehouses.map((w) => (
                  <option key={w.id} value={w.id}>
                    {w.code} — {w.name}
                  </option>
                ))}
              </select>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-slate-400 mb-1">Destination City</label>
                <input
                  value={destCity}
                  onChange={(e) => setDestCity(e.target.value)}
                  className="w-full rounded-xl bg-slate-100 dark:bg-[#111C33] border border-slate-300 dark:border-slate-700 px-3 py-2"
                />
              </div>
              <div>
                <label className="block text-slate-400 mb-1">Country</label>
                <input
                  value={destCountry}
                  onChange={(e) => setDestCountry(e.target.value)}
                  className="w-full rounded-xl bg-slate-100 dark:bg-[#111C33] border border-slate-300 dark:border-slate-700 px-3 py-2"
                />
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-slate-400 mb-1">Destination Region</label>
                <select
                  value={destRegion}
                  onChange={(e) => setDestRegion(e.target.value)}
                  className="w-full rounded-xl bg-slate-100 dark:bg-[#111C33] border border-slate-300 dark:border-slate-700 px-3 py-2"
                >
                  <option value="North America">North America</option>
                  <option value="Europe">Europe</option>
                  <option value="APAC">APAC</option>
                  <option value="LATAM">LATAM</option>
                </select>
              </div>
              <div>
                <label className="block text-slate-400 mb-1">Carrier</label>
                <select
                  value={carrier}
                  onChange={(e) => setCarrier(e.target.value)}
                  className="w-full rounded-xl bg-slate-100 dark:bg-[#111C33] border border-slate-300 dark:border-slate-700 px-3 py-2"
                >
                  {carriers.map((c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-slate-400 mb-1">Shipping Mode</label>
                <select
                  value={shippingMode}
                  onChange={(e) => setShippingMode(e.target.value)}
                  className="w-full rounded-xl bg-slate-100 dark:bg-[#111C33] border border-slate-300 dark:border-slate-700 px-3 py-2"
                >
                  <option value="Standard Class">Standard Class</option>
                  <option value="Second Class">Second Class</option>
                  <option value="First Class">First Class</option>
                  <option value="Same Day">Same Day</option>
                  <option value="Air Freight">Air Freight</option>
                </select>
              </div>
              <div>
                <label className="block text-slate-400 mb-1">Order Priority</label>
                <select
                  value={priority}
                  onChange={(e) => setPriority(e.target.value)}
                  className="w-full rounded-xl bg-slate-100 dark:bg-[#111C33] border border-slate-300 dark:border-slate-700 px-3 py-2"
                >
                  <option value="Critical">Critical</option>
                  <option value="High">High</option>
                  <option value="Medium">Medium</option>
                  <option value="Low">Low</option>
                </select>
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-slate-400 mb-1">Processing Time (hrs): {procHours}h</label>
                <input
                  type="range"
                  min={2}
                  max={72}
                  value={procHours}
                  onChange={(e) => setProcHours(Number(e.target.value))}
                  className="w-full accent-blue-500"
                />
              </div>
              <div>
                <label className="block text-slate-400 mb-1">Scheduled Days: {schedDays}d</label>
                <input
                  type="range"
                  min={1}
                  max={14}
                  step={0.5}
                  value={schedDays}
                  onChange={(e) => setSchedDays(Number(e.target.value))}
                  className="w-full accent-cyan-500"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={predicting}
              className="w-full py-2.5 rounded-xl bg-blue-600 hover:bg-blue-500 text-white font-semibold transition"
            >
              {predicting ? "Running ML Inference..." : "Predict Delivery Risk & SHAP Drivers"}
            </button>
          </form>
        </Card>

        {/* Prediction Output & SHAP Explanation */}
        <div className="lg:col-span-7 space-y-6">
          {result ? (
            <>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                <KpiCard
                  label="Delay Probability"
                  value={`${(result.delay_probability * 100).toFixed(1)}%`}
                  icon={<Truck className="w-4 h-4" />}
                  accent={result.delay_probability >= 0.6 ? "red" : result.delay_probability >= 0.35 ? "amber" : "emerald"}
                />
                <KpiCard label="Predicted Status" value={result.predicted_status} icon={<Truck className="w-4 h-4" />} accent="blue" />
                <KpiCard label="Expected Transit" value={`${result.expected_delivery_days}d`} sublabel={`${result.distance_km.toLocaleString()} km`} icon={<Truck className="w-4 h-4" />} accent="cyan" />
                <KpiCard label="Risk Class" value={result.risk_level} sublabel={result.model_used} icon={<Truck className="w-4 h-4" />} accent="amber" />
              </div>

              <Card title="Local SHAP Delay Feature Contributions" subtitle="Positive values push delay probability higher; negative values protect on-time delivery">
                <ShapBarChart items={result.contributing_factors} mode="local" height={230} />
                <div className="mt-4 p-3.5 rounded-xl bg-blue-500/10 border border-blue-500/20 flex items-start gap-2.5 text-xs">
                  <Sparkles className="w-4 h-4 text-blue-400 shrink-0 mt-0.5" />
                  <span>{result.business_explanation}</span>
                </div>
              </Card>
            </>
          ) : (
            <Card title="Shipment Risk Queue" subtitle="High-risk active shipments scored by the trained delivery classifier">
              <div className="space-y-2.5">
                {atRiskShipments.map((s) => (
                  <div key={s.id} className="p-3 rounded-xl bg-slate-50 dark:bg-[#111C33] border border-slate-200 dark:border-slate-800 flex items-center justify-between text-xs">
                    <div>
                      <span className="font-mono font-semibold text-blue-500">{s.tracking_number}</span>
                      <span className="text-slate-400 ml-2">
                        &rarr; {s.destination_city} ({s.carrier} • {s.shipping_mode})
                      </span>
                    </div>
                    <div className="flex items-center gap-3">
                      <span className="font-mono font-semibold text-amber-400">{(s.delay_probability * 100).toFixed(1)}%</span>
                      <StatusBadge value={s.risk_level} />
                    </div>
                  </div>
                ))}
              </div>
            </Card>
          )}
        </div>
      </div>
    </div>
  );
};
