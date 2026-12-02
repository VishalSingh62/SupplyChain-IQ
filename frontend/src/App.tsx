import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AppLayout } from "./components/layout/AppLayout";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { ThemeProvider } from "./context/ThemeContext";
import { ToastProvider } from "./context/ToastContext";
import { AiInsightsPage } from "./pages/AiInsightsPage";
import { AiReplenishmentPage } from "./pages/AiReplenishmentPage";
import { AuthPage } from "./pages/AuthPage";
import { DeliveryPredictionPage } from "./pages/DeliveryPredictionPage";
import { DemandForecastingPage } from "./pages/DemandForecastingPage";
import { ExecutiveDashboardPage } from "./pages/ExecutiveDashboardPage";
import { InventoryIntelligencePage } from "./pages/InventoryIntelligencePage";
import { ModelPerformancePage } from "./pages/ModelPerformancePage";
import { ReportsAnalyticsPage } from "./pages/ReportsAnalyticsPage";
import { RiskCenterPage } from "./pages/RiskCenterPage";
import { SettingsPage } from "./pages/SettingsPage";
import { ShipmentTrackingPage } from "./pages/ShipmentTrackingPage";
import { WarehouseAnalyticsPage } from "./pages/WarehouseAnalyticsPage";

const ProtectedShell: React.FC = () => {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="min-h-screen bg-[#060B18] flex items-center justify-center text-sm text-slate-400">
        Initializing SupplyChain IQ Control Tower...
      </div>
    );
  }
  if (!user) return <AuthPage />;
  return <AppLayout />;
};

export const AppRoutes: React.FC = () => (
  <Routes>
    <Route path="/" element={<ProtectedShell />}>
      <Route index element={<ExecutiveDashboardPage />} />
      <Route path="demand-forecasting" element={<DemandForecastingPage />} />
      <Route path="inventory" element={<InventoryIntelligencePage />} />
      <Route path="replenishment" element={<AiReplenishmentPage />} />
      <Route path="shipments" element={<ShipmentTrackingPage />} />
      <Route path="delivery-prediction" element={<DeliveryPredictionPage />} />
      <Route path="risk-center" element={<RiskCenterPage />} />
      <Route path="warehouses" element={<WarehouseAnalyticsPage />} />
      <Route path="ai-insights" element={<AiInsightsPage />} />
      <Route path="reports" element={<ReportsAnalyticsPage />} />
      <Route path="model-performance" element={<ModelPerformancePage />} />
      <Route path="settings" element={<SettingsPage />} />
    </Route>
    <Route path="*" element={<Navigate to="/" replace />} />
  </Routes>
);

export function App() {
  return (
    <ThemeProvider>
      <ToastProvider>
        <AuthProvider>
          <BrowserRouter>
            <AppRoutes />
          </BrowserRouter>
        </AuthProvider>
      </ToastProvider>
    </ThemeProvider>
  );
}

export default App;
