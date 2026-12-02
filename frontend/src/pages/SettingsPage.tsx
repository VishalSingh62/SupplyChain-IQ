import React, { useCallback, useEffect, useState } from "react";
import { Save, Shield } from "lucide-react";
import { Card, ErrorBanner, StatusBadge } from "../components/ui/Primitives";
import { useAuth } from "../context/AuthContext";
import { useTheme } from "../context/ThemeContext";
import { useToast } from "../context/ToastContext";
import { api } from "../lib/api";

interface SettingRow {
  setting_key: string;
  setting_value: string;
  description: string | null;
  updated_at: string;
}

interface UserRow {
  id: number;
  email: string;
  full_name: string;
  role: string;
  is_active: boolean;
  created_at: string;
}

export const SettingsPage: React.FC = () => {
  const { user, isAdmin } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const { showToast } = useToast();
  const [settings, setSettings] = useState<SettingRow[]>([]);
  const [users, setUsers] = useState<UserRow[]>([]);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      const sRes = await api.get<{ settings: SettingRow[] }>("/api/settings");
      setSettings(sRes.settings);
      if (isAdmin) {
        const uRes = await api.get<{ users: UserRow[] }>("/api/settings/users");
        setUsers(uRes.users);
      }
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load settings");
    }
  }, [isAdmin]);

  useEffect(() => {
    void load();
  }, [load]);

  const handleSaveSetting = async (row: SettingRow) => {
    try {
      await api.put("/api/settings", {
        setting_key: row.setting_key,
        setting_value: row.setting_value,
        description: row.description,
      });
      showToast(`Saved ${row.setting_key}`, "success");
    } catch (err: unknown) {
      showToast(err instanceof Error ? err.message : "Save failed", "error");
    }
  };

  const handleRoleToggle = async (u: UserRow) => {
    const nextRole = u.role === "admin" ? "analyst" : "admin";
    try {
      await api.patch(`/api/settings/users/${u.id}`, { role: nextRole, is_active: u.is_active });
      showToast(`Updated ${u.email} role to ${nextRole}`, "success");
      await load();
    } catch (err: unknown) {
      showToast(err instanceof Error ? err.message : "Role update failed", "error");
    }
  };

  if (error) return <ErrorBanner message={error} onRetry={load} />;

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card title="Profile & Appearance" subtitle="Personal operator settings and display mode">
          <div className="space-y-4 text-xs">
            <div className="flex items-center justify-between p-3 rounded-xl bg-slate-100 dark:bg-[#111C33]">
              <div>
                <div className="font-semibold text-slate-900 dark:text-white">{user?.full_name}</div>
                <div className="text-slate-400">{user?.email}</div>
              </div>
              <StatusBadge value={user?.role || "analyst"} />
            </div>
            <div className="flex items-center justify-between p-3 rounded-xl border border-slate-200 dark:border-slate-800">
              <div>
                <div className="font-semibold">Interface Theme</div>
                <div className="text-slate-400">Current: {theme === "dark" ? "Dark Navy Control Tower" : "Light Enterprise"}</div>
              </div>
              <button
                onClick={toggleTheme}
                className="px-3.5 py-1.5 rounded-xl bg-blue-600 text-white font-semibold"
              >
                Switch to {theme === "dark" ? "Light" : "Dark"}
              </button>
            </div>
          </div>
        </Card>

        <Card title="Supply Chain & ML Operational Thresholds" subtitle={isAdmin ? "Configure SLA & alert parameters" : "Read-only (Admin role required to edit)"}>
          <div className="space-y-3 text-xs">
            {settings.map((s, idx) => (
              <div key={s.setting_key} className="p-3 rounded-xl bg-slate-100 dark:bg-[#111C33] space-y-1.5">
                <div className="flex items-center justify-between">
                  <span className="font-mono font-semibold text-blue-400">{s.setting_key}</span>
                  {isAdmin && (
                    <button
                      onClick={() => handleSaveSetting(s)}
                      className="inline-flex items-center gap-1 text-emerald-400 hover:text-emerald-300 font-semibold"
                    >
                      <Save className="w-3.5 h-3.5" /> Save
                    </button>
                  )}
                </div>
                <input
                  disabled={!isAdmin}
                  value={s.setting_value}
                  onChange={(e) => {
                    const copy = [...settings];
                    copy[idx] = { ...s, setting_value: e.target.value };
                    setSettings(copy);
                  }}
                  className="w-full rounded-lg bg-white dark:bg-[#080F1E] border border-slate-300 dark:border-slate-700 px-2.5 py-1.5 font-mono"
                />
                {s.description && <p className="text-[11px] text-slate-400">{s.description}</p>}
              </div>
            ))}
          </div>
        </Card>
      </div>

      {isAdmin && (
        <Card title="Role-Based Access Control (Admin)" subtitle="Manage Admin and Analyst operator privileges">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-200 dark:border-slate-800 text-slate-400">
                  <th className="pb-2.5">Name</th>
                  <th className="pb-2.5">Email</th>
                  <th className="pb-2.5">Role</th>
                  <th className="pb-2.5">Status</th>
                  <th className="pb-2.5 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800/70">
                {users.map((u) => (
                  <tr key={u.id}>
                    <td className="py-2.5 font-medium">{u.full_name}</td>
                    <td className="py-2.5 font-mono text-slate-400">{u.email}</td>
                    <td className="py-2.5">
                      <span className="inline-flex items-center gap-1 font-semibold uppercase text-[11px] text-blue-400">
                        <Shield className="w-3 h-3" /> {u.role}
                      </span>
                    </td>
                    <td className="py-2.5">
                      <StatusBadge value={u.is_active ? "Healthy" : "Failed"} />
                    </td>
                    <td className="py-2.5 text-right">
                      {u.id !== user?.id && (
                        <button
                          onClick={() => handleRoleToggle(u)}
                          className="px-2.5 py-1 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 text-[11px]"
                        >
                          Switch to {u.role === "admin" ? "Analyst" : "Admin"}
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}
    </div>
  );
};
