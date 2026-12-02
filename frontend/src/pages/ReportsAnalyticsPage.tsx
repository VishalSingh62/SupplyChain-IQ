import React, { useState } from "react";
import { Download, FileSpreadsheet, FileText, UploadCloud } from "lucide-react";
import { Card } from "../components/ui/Primitives";
import { useToast } from "../context/ToastContext";
import { api } from "../lib/api";

export const ReportsAnalyticsPage: React.FC = () => {
  const { showToast } = useToast();
  const [file, setFile] = useState<File | null>(null);
  const [datasetType, setDatasetType] = useState<"auto" | "demand" | "shipments">("auto");
  const [retrain, setRetrain] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [uploadResult, setUploadResult] = useState<{
    dataset_type: string;
    rows_processed: number;
    rows_inserted: number;
    retrained_model: string | null;
    dataset_source: string;
  } | null>(null);

  const handleDownloadCsv = async (reportType: "inventory" | "shipments" | "replenishment") => {
    try {
      await api.downloadFile(`/api/reports/export/csv?report_type=${reportType}`, `supplychain_iq_${reportType}.csv`);
      showToast(`Exported ${reportType} CSV report`, "success");
    } catch (err: unknown) {
      showToast(err instanceof Error ? err.message : "CSV export failed", "error");
    }
  };

  const handleDownloadPdf = async () => {
    try {
      await api.downloadFile("/api/reports/export/pdf", "supplychain_iq_executive_report.pdf");
      showToast("Executive PDF report downloaded", "success");
    } catch (err: unknown) {
      showToast(err instanceof Error ? err.message : "PDF export failed", "error");
    }
  };

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) return;
    setUploading(true);
    try {
      const form = new FormData();
      form.append("file", file);
      form.append("dataset_type", datasetType);
      form.append("retrain_models", String(retrain));
      const res = await api.post<{
        dataset_type: string;
        rows_processed: number;
        rows_inserted: number;
        retrained_model: string | null;
        dataset_source: string;
      }>("/api/datasets/upload", form);
      setUploadResult(res);
      showToast(`Dataset ingested (${res.rows_processed} rows processed)`, "success");
    } catch (err: unknown) {
      showToast(err instanceof Error ? err.message : "Dataset upload failed", "error");
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Export Center */}
      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-4">
        <Card className="flex flex-col justify-between">
          <div>
            <div className="w-10 h-10 rounded-xl bg-red-500/10 text-red-400 flex items-center justify-center mb-3">
              <FileText className="w-5 h-5" />
            </div>
            <h3 className="font-display text-sm font-bold">Executive Operations Brief (PDF)</h3>
            <p className="text-xs text-slate-400 mt-1">
              Board-ready PDF summarizing KPIs, critical stockout alerts, and warehouse hub scorecards.
            </p>
          </div>
          <button
            onClick={handleDownloadPdf}
            className="mt-4 w-full py-2 rounded-xl bg-blue-600 hover:bg-blue-500 text-white text-xs font-semibold inline-flex items-center justify-center gap-2 transition"
          >
            <Download className="w-3.5 h-3.5" /> Download PDF Report
          </button>
        </Card>

        <Card className="flex flex-col justify-between">
          <div>
            <div className="w-10 h-10 rounded-xl bg-emerald-500/10 text-emerald-400 flex items-center justify-center mb-3">
              <FileSpreadsheet className="w-5 h-5" />
            </div>
            <h3 className="font-display text-sm font-bold">Inventory Risk Register (CSV)</h3>
            <p className="text-xs text-slate-400 mt-1">
              Full SKU-warehouse inventory snapshot, stockout probabilities, and excess units.
            </p>
          </div>
          <button
            onClick={() => handleDownloadCsv("inventory")}
            className="mt-4 w-full py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-100 text-xs font-semibold inline-flex items-center justify-center gap-2 transition"
          >
            <Download className="w-3.5 h-3.5" /> Export Inventory CSV
          </button>
        </Card>

        <Card className="flex flex-col justify-between">
          <div>
            <div className="w-10 h-10 rounded-xl bg-cyan-500/10 text-cyan-400 flex items-center justify-center mb-3">
              <FileSpreadsheet className="w-5 h-5" />
            </div>
            <h3 className="font-display text-sm font-bold">Shipment Risk Telemetry (CSV)</h3>
            <p className="text-xs text-slate-400 mt-1">
              Carrier lanes, transit distances, scheduled vs actual days, and ML delay predictions.
            </p>
          </div>
          <button
            onClick={() => handleDownloadCsv("shipments")}
            className="mt-4 w-full py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-100 text-xs font-semibold inline-flex items-center justify-center gap-2 transition"
          >
            <Download className="w-3.5 h-3.5" /> Export Shipments CSV
          </button>
        </Card>

        <Card className="flex flex-col justify-between">
          <div>
            <div className="w-10 h-10 rounded-xl bg-amber-500/10 text-amber-400 flex items-center justify-center mb-3">
              <FileSpreadsheet className="w-5 h-5" />
            </div>
            <h3 className="font-display text-sm font-bold">AI Purchase Orders (CSV)</h3>
            <p className="text-xs text-slate-400 mt-1">
              SciPy EOQ batch sizes, reorder points, safety stock, and modeled cost savings.
            </p>
          </div>
          <button
            onClick={() => handleDownloadCsv("replenishment")}
            className="mt-4 w-full py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-100 text-xs font-semibold inline-flex items-center justify-center gap-2 transition"
          >
            <Download className="w-3.5 h-3.5" /> Export Replenishment CSV
          </button>
        </Card>
      </div>

      {/* Custom CSV Ingestion Pipeline */}
      <Card
        title="Custom Dataset Upload & ML Pipeline Ingestion"
        subtitle="Upload Kaggle M5-compatible demand CSVs or DataCo-compatible shipment CSVs to clean, persist in MySQL, and retrain ML models"
      >
        <form onSubmit={handleUpload} className="grid grid-cols-1 lg:grid-cols-12 gap-4 items-end">
          <div className="lg:col-span-5">
            <label className="block text-xs text-slate-400 mb-1.5">Select CSV File (max 15MB)</label>
            <input
              type="file"
              accept=".csv"
              onChange={(e) => setFile(e.target.files?.[0] || null)}
              className="w-full text-xs text-slate-300 file:mr-3 file:py-2 file:px-4 file:rounded-xl file:border-0 file:text-xs file:font-semibold file:bg-blue-600/20 file:text-blue-400 hover:file:bg-blue-600/30"
            />
          </div>
          <div className="lg:col-span-3">
            <label className="block text-xs text-slate-400 mb-1.5">Dataset Schema Pipeline</label>
            <select
              value={datasetType}
              onChange={(e) => setDatasetType(e.target.value as "auto" | "demand" | "shipments")}
              className="w-full rounded-xl bg-slate-100 dark:bg-[#111C33] border border-slate-300 dark:border-slate-700 px-3 py-2 text-xs"
            >
              <option value="auto">Auto-Detect Schema</option>
              <option value="demand">M5 / Demand History Pipeline</option>
              <option value="shipments">DataCo / Shipment Logistics Pipeline</option>
            </select>
          </div>
          <div className="lg:col-span-2 flex items-center gap-2 pb-2">
            <input
              id="retrainChk"
              type="checkbox"
              checked={retrain}
              onChange={(e) => setRetrain(e.target.checked)}
              className="rounded border-slate-600"
            />
            <label htmlFor="retrainChk" className="text-xs text-slate-300">
              Retrain ML Models
            </label>
          </div>
          <div className="lg:col-span-2">
            <button
              type="submit"
              disabled={!file || uploading}
              className="w-full py-2.5 px-4 rounded-xl bg-blue-600 hover:bg-blue-500 disabled:opacity-40 text-white text-xs font-semibold inline-flex items-center justify-center gap-2 transition"
            >
              <UploadCloud className="w-4 h-4" />
              {uploading ? "Ingesting..." : "Upload & Process"}
            </button>
          </div>
        </form>

        {uploadResult && (
          <div className="mt-4 p-4 rounded-xl bg-emerald-500/10 border border-emerald-500/30 text-xs text-emerald-200">
            Processed <strong>{uploadResult.rows_processed}</strong> rows via{" "}
            <strong>{uploadResult.dataset_type}</strong> pipeline ({uploadResult.rows_inserted} new rows inserted). Source:{" "}
            <strong>{uploadResult.dataset_source}</strong>
            {uploadResult.retrained_model && ` • Champion model updated: ${uploadResult.retrained_model}`}
          </div>
        )}
      </Card>
    </div>
  );
};
