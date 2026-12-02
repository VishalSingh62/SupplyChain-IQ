import React, { useCallback, useEffect, useState } from "react";
import { NavLink, Outlet, useLocation } from "react-router-dom";
import {
  Activity,
  BarChart3,
  Bell,
  Boxes,
  BrainCircuit,
  ChevronLeft,
  ChevronRight,
  Cpu,
  FileBarChart2,
  LayoutDashboard,
  LogOut,
  MapPinned,
  Menu,
  Moon,
  PackageCheck,
  Settings,
  ShieldAlert,
  Sparkles,
  Sun,
  TrendingUp,
  Truck,
  Warehouse,
  X,
} from "lucide-react";
import { motion } from "framer-motion";
import { useAuth } from "../../context/AuthContext";
import { useTheme } from "../../context/ThemeContext";
import { api } from "../../lib/api";
import type { NotificationItem } from "../../types";

const NAV_GROUPS = [
  {
    title: "Control Tower",
    items: [
      { to: "/", label: "Executive Dashboard", icon: LayoutDashboard },
      { to: "/ai-insights", label: "AI Insights & XAI", icon: Sparkles },
    ],
  },
  {
    title: "Predictive ML",
    items: [
      { to: "/demand-forecasting", label: "Demand Forecasting", icon: TrendingUp },
      { to: "/inventory", label: "Inventory Intelligence", icon: Boxes },
      { to: "/replenishment", label: "AI Replenishment", icon: PackageCheck },
      { to: "/model-performance", label: "Model Evaluation", icon: Cpu },
    ],
  },
  {
    title: "Logistics & Risk",
    items: [
      { to: "/shipments", label: "Shipment Tracking", icon: MapPinned },
      { to: "/delivery-prediction", label: "Delivery Prediction", icon: Truck },
      { to: "/risk-center", label: "Supply Chain Risk", icon: ShieldAlert },
      { to: "/warehouses", label: "Warehouse Analytics", icon: Warehouse },
    ],
  },
  {
    title: "Operations",
    items: [
      { to: "/reports", label: "Reports & Datasets", icon: FileBarChart2 },
      { to: "/settings", label: "Settings", icon: Settings },
    ],
  },
];

export const AppLayout: React.FC = () => {
  const { user, logout } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const location = useLocation();
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);

  const loadNotifications = useCallback(async () => {
    try {
      const data = await api.get<{ unread_count: number; items: NotificationItem[] }>("/api/notifications");
      setNotifications(data.items);
      setUnreadCount(data.unread_count);
    } catch {
      // silent fail for background poll
    }
  }, []);

  useEffect(() => {
    void loadNotifications();
  }, [loadNotifications, location.pathname]);

  const handleMarkRead = async (id: number) => {
    await api.patch(`/api/notifications/${id}/read`);
    await loadNotifications();
  };

  const handleMarkAllRead = async () => {
    await api.post("/api/notifications/read-all");
    await loadNotifications();
  };

  const handleThemeToggle = async () => {
    const next = theme === "dark" ? "light" : "dark";
    toggleTheme();
    try {
      await api.patch("/api/auth/theme", { theme_preference: next });
    } catch {
      // ignore if offline
    }
  };

  const currentTitle =
    NAV_GROUPS.flatMap((g) => g.items).find((i) => i.to === location.pathname)?.label || "Control Tower";

  const sidebarContent = (
    <div className="flex flex-col h-full bg-white dark:bg-[#080F1E] border-r border-slate-200 dark:border-slate-800/80">
      {/* Logo Header */}
      <div className="h-16 px-4 flex items-center justify-between border-b border-slate-200 dark:border-slate-800/80">
        <div className="flex items-center gap-2.5 overflow-hidden">
          <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-blue-500 to-cyan-500 flex items-center justify-center shadow-glow shrink-0">
            <BrainCircuit className="w-5 h-5 text-white" />
          </div>
          {!collapsed && (
            <div className="leading-tight">
              <div className="font-display font-bold text-sm tracking-tight text-slate-900 dark:text-white">
                SupplyChain <span className="text-blue-500">IQ</span>
              </div>
              <div className="text-[10px] font-medium text-slate-500 dark:text-slate-400 uppercase tracking-wider">
                Control Tower
              </div>
            </div>
          )}
        </div>
        <button
          onClick={() => setCollapsed((c) => !c)}
          className="hidden lg:flex w-7 h-7 rounded-lg items-center justify-center text-slate-400 hover:text-slate-700 dark:hover:text-white hover:bg-slate-100 dark:hover:bg-slate-800 transition"
          title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
        >
          {collapsed ? <ChevronRight className="w-4 h-4" /> : <ChevronLeft className="w-4 h-4" />}
        </button>
        <button
          onClick={() => setMobileOpen(false)}
          className="lg:hidden w-7 h-7 rounded-lg flex items-center justify-center text-slate-400"
        >
          <X className="w-4 h-4" />
        </button>
      </div>

      {/* Navigation Links */}
      <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-5">
        {NAV_GROUPS.map((group) => (
          <div key={group.title}>
            {!collapsed && (
              <div className="px-2.5 mb-1.5 text-[10px] font-semibold uppercase tracking-widest text-slate-400 dark:text-slate-500">
                {group.title}
              </div>
            )}
            <div className="space-y-1">
              {group.items.map((item) => {
                const Icon = item.icon;
                return (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    end={item.to === "/"}
                    onClick={() => setMobileOpen(false)}
                    className={({ isActive }) =>
                      `group flex items-center gap-3 px-2.5 py-2 rounded-xl text-[13px] font-medium transition-all ${
                        isActive
                          ? "bg-blue-600/15 text-blue-600 dark:text-blue-400 border border-blue-500/30 shadow-sm"
                          : "text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800/60 hover:text-slate-900 dark:hover:text-slate-100 border border-transparent"
                      }`
                    }
                    title={collapsed ? item.label : undefined}
                  >
                    <Icon className="w-4 h-4 shrink-0" />
                    {!collapsed && <span className="truncate">{item.label}</span>}
                  </NavLink>
                );
              })}
            </div>
          </div>
        ))}
      </nav>

      {/* User Profile Footer */}
      <div className="p-3 border-t border-slate-200 dark:border-slate-800/80">
        <div className={`flex items-center ${collapsed ? "justify-center" : "justify-between"} gap-2 p-2 rounded-xl bg-slate-100/80 dark:bg-[#0D1526]`}>
          <div className="flex items-center gap-2.5 min-w-0">
            <div className="w-8 h-8 rounded-lg bg-gradient-to-tr from-blue-600 to-indigo-500 text-white font-semibold text-xs flex items-center justify-center shrink-0">
              {user?.full_name?.slice(0, 2).toUpperCase() || "SC"}
            </div>
            {!collapsed && (
              <div className="min-w-0">
                <div className="text-xs font-semibold text-slate-900 dark:text-slate-100 truncate">
                  {user?.full_name}
                </div>
                <div className="text-[10px] uppercase tracking-wider font-medium text-blue-500">
                  {user?.role}
                </div>
              </div>
            )}
          </div>
          {!collapsed && (
            <button
              onClick={logout}
              className="p-1.5 rounded-lg text-slate-400 hover:text-red-500 hover:bg-red-500/10 transition"
              title="Sign out"
            >
              <LogOut className="w-4 h-4" />
            </button>
          )}
        </div>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen flex bg-slate-50 dark:bg-[#060B18] text-slate-900 dark:text-slate-100">
      {/* Desktop Sidebar */}
      <aside className={`hidden lg:block shrink-0 transition-all duration-200 ${collapsed ? "w-[72px]" : "w-64"}`}>
        <div className="sticky top-0 h-screen">{sidebarContent}</div>
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div className="fixed inset-0 bg-black/60 backdrop-blur-sm" onClick={() => setMobileOpen(false)} />
          <div className="relative w-64 h-full z-10">{sidebarContent}</div>
        </div>
      )}

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Top Control Bar */}
        <header className="sticky top-0 z-30 h-16 px-4 lg:px-6 bg-white/85 dark:bg-[#060B18]/85 backdrop-blur-md border-b border-slate-200 dark:border-slate-800/80 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3 min-w-0">
            <button
              onClick={() => setMobileOpen(true)}
              className="lg:hidden p-2 rounded-lg text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800"
            >
              <Menu className="w-5 h-5" />
            </button>
            <div>
              <h1 className="font-display text-base lg:text-lg font-bold tracking-tight text-slate-900 dark:text-white truncate">
                {currentTitle}
              </h1>
            </div>
            <span className="hidden md:inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[11px] font-medium bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border border-emerald-500/20">
              <Activity className="w-3 h-3" /> ML Engine Live
            </span>
          </div>

          <div className="flex items-center gap-2">
            {/* Theme Toggle */}
            <button
              onClick={handleThemeToggle}
              className="p-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-[#0D1526] text-slate-600 dark:text-slate-300 hover:border-blue-500/40 transition"
              title="Toggle Dark / Light Mode"
              aria-label="Toggle theme"
            >
              {theme === "dark" ? <Sun className="w-4 h-4 text-amber-400" /> : <Moon className="w-4 h-4 text-slate-700" />}
            </button>

            {/* Notification Bell */}
            <div className="relative">
              <button
                onClick={() => setNotifOpen((o) => !o)}
                className="relative p-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-[#0D1526] text-slate-600 dark:text-slate-300 hover:border-blue-500/40 transition"
                aria-label="Notifications"
              >
                <Bell className="w-4 h-4" />
                {unreadCount > 0 && (
                  <span className="absolute -top-1 -right-1 min-w-[18px] h-[18px] px-1 rounded-full bg-red-500 text-white text-[10px] font-bold flex items-center justify-center">
                    {unreadCount}
                  </span>
                )}
              </button>

              {notifOpen && (
                <div className="absolute right-0 mt-2 w-80 sm:w-96 rounded-2xl bg-white dark:bg-[#0D1526] border border-slate-200 dark:border-slate-800 shadow-2xl z-50 overflow-hidden">
                  <div className="px-4 py-3 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
                    <span className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                      Risk & Operations Alerts ({unreadCount})
                    </span>
                    <button
                      onClick={handleMarkAllRead}
                      className="text-xs font-medium text-blue-500 hover:text-blue-400"
                    >
                      Mark all read
                    </button>
                  </div>
                  <div className="max-h-80 overflow-y-auto divide-y divide-slate-100 dark:divide-slate-800/80">
                    {notifications.length === 0 ? (
                      <div className="p-6 text-center text-xs text-slate-500">No notifications yet.</div>
                    ) : (
                      notifications.map((n) => (
                        <div
                          key={n.id}
                          onClick={() => handleMarkRead(n.id)}
                          className={`p-3.5 cursor-pointer transition hover:bg-slate-50 dark:hover:bg-slate-800/40 ${
                            !n.is_read ? "bg-blue-500/5" : ""
                          }`}
                        >
                          <div className="flex items-center justify-between gap-2">
                            <span
                              className={`text-[10px] font-semibold uppercase px-1.5 py-0.5 rounded ${
                                n.severity === "critical"
                                  ? "bg-red-500/15 text-red-400"
                                  : n.severity === "warning"
                                  ? "bg-amber-500/15 text-amber-400"
                                  : "bg-blue-500/15 text-blue-400"
                              }`}
                            >
                              {n.severity}
                            </span>
                            {!n.is_read && <span className="w-2 h-2 rounded-full bg-blue-500" />}
                          </div>
                          <div className="text-xs font-semibold text-slate-900 dark:text-slate-100 mt-1">{n.title}</div>
                          <div className="text-[11px] text-slate-500 dark:text-slate-400 mt-0.5 leading-snug">{n.message}</div>
                        </div>
                      ))
                    )}
                  </div>
                </div>
              )}
            </div>
          </div>
        </header>

        {/* Page Body */}
        <main className="flex-1 p-4 lg:p-6 max-w-[1600px] w-full mx-auto">
          <motion.div
            key={location.pathname}
            initial={{ opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.18 }}
          >
            <Outlet />
          </motion.div>
        </main>
      </div>
    </div>
  );
};
