import React, { useState } from "react";
import { ArrowRight, BrainCircuit, Lock, Mail, ShieldCheck, User as UserIcon } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";

export const AuthPage: React.FC = () => {
  const { login, register } = useAuth();
  const { showToast } = useToast();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("admin@supplychainiq.ai");
  const [password, setPassword] = useState("Admin@1234");
  const [fullName, setFullName] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      if (mode === "login") {
        await login(email, password);
        showToast("Signed in to SupplyChain IQ Control Tower", "success");
      } else {
        await register(email, fullName, password);
        showToast("Account created successfully", "success");
      }
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Authentication failed";
      setError(msg);
    } finally {
      setSubmitting(false);
    }
  };

  const fillDemo = (role: "admin" | "analyst") => {
    setMode("login");
    if (role === "admin") {
      setEmail("admin@supplychainiq.ai");
      setPassword("Admin@1234");
    } else {
      setEmail("analyst@supplychainiq.ai");
      setPassword("Analyst@1234");
    }
  };

  return (
    <div className="min-h-screen bg-[#060B18] text-slate-100 flex items-center justify-center p-4 relative overflow-hidden">
      <div className="absolute inset-0 bg-[radial-gradient(circle_at_25%_20%,rgba(59,130,246,0.16),transparent_45%),radial-gradient(circle_at_80%_75%,rgba(6,182,212,0.12),transparent_45%)] pointer-events-none" />

      <div className="relative z-10 max-w-4xl w-full grid grid-cols-1 lg:grid-cols-2 rounded-3xl overflow-hidden border border-slate-800/90 bg-[#0D1526]/95 shadow-2xl">
        {/* Left Brand Panel */}
        <div className="p-8 lg:p-10 bg-gradient-to-br from-[#0D1830] to-[#080E1C] border-b lg:border-b-0 lg:border-r border-slate-800/80 flex flex-col justify-between">
          <div>
            <div className="flex items-center gap-3">
              <div className="w-11 h-11 rounded-2xl bg-gradient-to-br from-blue-500 to-cyan-500 flex items-center justify-center shadow-glow">
                <BrainCircuit className="w-6 h-6 text-white" />
              </div>
              <div>
                <div className="font-display text-xl font-bold tracking-tight text-white">
                  SupplyChain <span className="text-blue-400">IQ</span>
                </div>
                <div className="text-[11px] uppercase tracking-widest text-slate-400">
                  AI Logistics Control Tower
                </div>
              </div>
            </div>

            <h2 className="font-display text-2xl font-bold text-white mt-8 leading-snug">
              Predictive intelligence across demand, inventory, and global freight.
            </h2>
            <p className="text-sm text-slate-400 mt-3 leading-relaxed">
              Combine XGBoost, Prophet, SciPy EOQ optimization, and SHAP explainability in a unified enterprise command center.
            </p>
          </div>

          <div className="mt-8 space-y-3">
            <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              Demo Access Profiles
            </div>
            <div className="grid grid-cols-2 gap-2.5">
              <button
                type="button"
                onClick={() => fillDemo("admin")}
                className="text-left p-3 rounded-xl bg-slate-900/80 border border-slate-800 hover:border-blue-500/50 transition"
              >
                <div className="text-xs font-semibold text-blue-400 flex items-center gap-1.5">
                  <ShieldCheck className="w-3.5 h-3.5" /> Admin Demo
                </div>
                <div className="text-[11px] text-slate-400 mt-0.5 truncate">admin@supplychainiq.ai</div>
              </button>
              <button
                type="button"
                onClick={() => fillDemo("analyst")}
                className="text-left p-3 rounded-xl bg-slate-900/80 border border-slate-800 hover:border-cyan-500/50 transition"
              >
                <div className="text-xs font-semibold text-cyan-400 flex items-center gap-1.5">
                  <UserIcon className="w-3.5 h-3.5" /> Analyst Demo
                </div>
                <div className="text-[11px] text-slate-400 mt-0.5 truncate">analyst@supplychainiq.ai</div>
              </button>
            </div>
          </div>
        </div>

        {/* Right Form Panel */}
        <div className="p-8 lg:p-10 flex flex-col justify-center">
          <div className="flex gap-2 p-1 rounded-xl bg-slate-900/90 border border-slate-800 mb-6 w-fit">
            <button
              type="button"
              onClick={() => setMode("login")}
              className={`px-4 py-1.5 rounded-lg text-xs font-semibold transition ${
                mode === "login" ? "bg-blue-600 text-white" : "text-slate-400 hover:text-white"
              }`}
            >
              Sign In
            </button>
            <button
              type="button"
              onClick={() => setMode("register")}
              className={`px-4 py-1.5 rounded-lg text-xs font-semibold transition ${
                mode === "register" ? "bg-blue-600 text-white" : "text-slate-400 hover:text-white"
              }`}
            >
              Create Account
            </button>
          </div>

          <h3 className="font-display text-xl font-bold text-white">
            {mode === "login" ? "Welcome back" : "Create Analyst Account"}
          </h3>
          <p className="text-xs text-slate-400 mt-1">
            {mode === "login"
              ? "Authenticate to access live ML forecasts and logistics telemetry."
              : "Register for real-time supply chain analytics and simulations."}
          </p>

          {error && (
            <div className="mt-4 p-3 rounded-xl bg-red-500/10 border border-red-500/30 text-xs text-red-300">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="mt-5 space-y-4">
            {mode === "register" && (
              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1.5">Full Name</label>
                <div className="relative">
                  <UserIcon className="w-4 h-4 text-slate-500 absolute left-3.5 top-3" />
                  <input
                    type="text"
                    required
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    placeholder="Alex Rivera"
                    className="w-full pl-10 pr-3.5 py-2.5 rounded-xl bg-slate-900/90 border border-slate-800 text-sm text-white focus:outline-none focus:border-blue-500"
                  />
                </div>
              </div>
            )}

            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5">Work Email</label>
              <div className="relative">
                <Mail className="w-4 h-4 text-slate-500 absolute left-3.5 top-3" />
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="w-full pl-10 pr-3.5 py-2.5 rounded-xl bg-slate-900/90 border border-slate-800 text-sm text-white focus:outline-none focus:border-blue-500"
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5">Password</label>
              <div className="relative">
                <Lock className="w-4 h-4 text-slate-500 absolute left-3.5 top-3" />
                <input
                  type="password"
                  required
                  minLength={6}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="w-full pl-10 pr-3.5 py-2.5 rounded-xl bg-slate-900/90 border border-slate-800 text-sm text-white focus:outline-none focus:border-blue-500"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="w-full py-2.5 px-4 rounded-xl bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-white font-semibold text-sm flex items-center justify-center gap-2 transition shadow-glow"
            >
              {submitting ? "Authenticating..." : mode === "login" ? "Enter Control Tower" : "Register & Enter"}
              <ArrowRight className="w-4 h-4" />
            </button>
          </form>
        </div>
      </div>
    </div>
  );
};
