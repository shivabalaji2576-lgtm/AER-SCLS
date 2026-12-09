import React, { useState } from "react";
import {
  Activity,
  Bell,
  Bot,
  Boxes,
  Cpu,
  FlaskConical,
  Globe,
  LogIn,
  Menu,
  PackageCheck,
  Radio,
  RotateCcw,
  Route as RouteIcon,
  ShieldAlert,
  Truck,
  X,
} from "lucide-react";
import { ROLE_LABELS, useAuth } from "../context/AuthContext";
import StatusBadge from "./StatusBadge";

export const NAV_ITEMS = [
  { id: "dashboard", label: "Emergency Command Center", icon: Activity },
  { id: "agents", label: "AI Agent Swarm & History", icon: Bot },
  { id: "simulation", label: "Disaster Simulation Lab", icon: FlaskConical },
  { id: "disasters", label: "Disaster Monitoring", icon: ShieldAlert },
  { id: "requests", label: "Emergency Supply Requests", icon: Radio },
  { id: "warehouses", label: "Warehouses & Inventory", icon: Boxes },
  { id: "fleet", label: "Emergency Fleet", icon: Truck },
  { id: "routes", label: "Safe Route Planning", icon: RouteIcon },
  { id: "deliveries", label: "Relief Deliveries", icon: PackageCheck },
  { id: "models", label: "AI Model Control Center", icon: Cpu },
  { id: "network", label: "Network & Partners", icon: Globe },
];

export default function Layout({
  activePage,
  onNavigate,
  notifications = { unread_count: 0, items: [] },
  onMarkRead,
  onMarkAllRead,
  onResetDemo,
  onOpenLogin,
  demoMode = true,
  children,
}) {
  const { user, switchDemoRole } = useAuth();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [resetting, setResetting] = useState(false);

  const handleReset = async () => {
    if (!onResetDemo) return;
    setResetting(true);
    try {
      await onResetDemo();
    } finally {
      setResetting(false);
    }
  };

  return (
    <div className="min-h-screen flex flex-col text-slate-100">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-50 px-3 py-2 rounded-lg bg-amber-400 text-slate-950 font-bold text-xs"
      >
        Skip to main content
      </a>
      {/* Preserved NextGen Top Navbar */}
      <header className="main-navbar fixed top-0 left-0 right-0 z-40 px-4 py-2.5 flex items-center justify-between shadow-lg">
        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={() => setSidebarOpen((v) => !v)}
            className="lg:hidden p-2 rounded-lg border border-slate-700 text-slate-200 hover:border-amber-400"
            aria-label="Toggle navigation"
            aria-expanded={sidebarOpen}
          >
            {sidebarOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
          </button>
          <button
            type="button"
            onClick={() => onNavigate("dashboard")}
            className="flex items-center gap-2.5 text-left"
          >
            <img
              src="https://res.cloudinary.com/dtlgnsawx/image/upload/v1763976700/animated_logo_design_it215k.png"
              className="img1"
              alt="AER-SCLS Logo"
            />
            <div>
              <div className="brand-text leading-tight">AER-SCLS</div>
              <div className="text-[11px] text-amber-400/90 tracking-wide">
                Autonomous Emergency Response &amp; Supply Chain Logistics Swarm
              </div>
            </div>
          </button>
        </div>

        <div className="flex items-center gap-2.5">
          {demoMode && (
            <span className="hidden sm:inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-bold bg-amber-500/20 border border-amber-400/60 text-amber-300">
              <span className="w-2 h-2 rounded-full bg-amber-400 animate-pulse" />
              DEMO MODE
            </span>
          )}

          {onResetDemo && (
            <button
              type="button"
              onClick={handleReset}
              disabled={resetting}
              className="cmd-btn-secondary !px-3 !py-1.5 text-xs"
              title="Restore initial demo dataset"
            >
              <RotateCcw className={`w-3.5 h-3.5 ${resetting ? "animate-spin" : ""}`} />
              <span className="hidden md:inline">Reset Demo</span>
            </button>
          )}

          {/* Role Switcher (Demo) */}
          <div className="hidden md:flex items-center gap-1.5 bg-slate-900 border border-slate-700 rounded-xl px-2.5 py-1">
            <label htmlFor="demo-role-select" className="text-[10px] uppercase text-slate-300">
              Role:
            </label>
            <select
              id="demo-role-select"
              aria-label="Switch active demo role"
              value={user?.role || "EMERGENCY_COORDINATOR"}
              onChange={(e) => switchDemoRole(e.target.value)}
              className="bg-transparent text-xs font-semibold text-amber-300 focus:outline-none cursor-pointer"
              title="Switch active RBAC role (Demo Mode)"
            >
              {Object.entries(ROLE_LABELS).map(([k, lbl]) => (
                <option key={k} value={k} className="bg-slate-900 text-slate-100">
                  {lbl}
                </option>
              ))}
            </select>
          </div>

          <button
            type="button"
            onClick={onOpenLogin}
            className="cmd-btn-secondary !px-2.5 !py-1.5 text-xs"
            title="Account & Role Login"
          >
            <LogIn className="w-3.5 h-3.5" />
            <span className="hidden sm:inline">{user ? user.username : "Login"}</span>
          </button>

          {/* Notification Bell */}
          <div className="relative">
            <button
              type="button"
              onClick={() => setNotifOpen((v) => !v)}
              className="relative p-2 rounded-xl bg-slate-900 border border-slate-700 hover:border-amber-400 text-slate-200"
              aria-label={`Notifications (${notifications.unread_count} unread)`}
              aria-expanded={notifOpen}
            >
              <Bell className="w-4 h-4" />
              {notifications.unread_count > 0 && (
                <span className="absolute -top-1 -right-1 min-w-[18px] h-[18px] px-1 rounded-full bg-red-500 text-[10px] font-bold text-white flex items-center justify-center">
                  {notifications.unread_count}
                </span>
              )}
            </button>

            {notifOpen && (
              <div className="absolute right-0 mt-2 w-80 sm:w-96 bg-[#020617] border border-slate-700 rounded-2xl shadow-2xl z-50 overflow-hidden">
                <div className="px-4 py-3 border-b border-slate-800 flex items-center justify-between">
                  <span className="text-sm font-bold text-slate-100">
                    Alerts &amp; Swarm Notifications ({notifications.unread_count} unread)
                  </span>
                  <button
                    type="button"
                    onClick={onMarkAllRead}
                    className="text-xs text-amber-400 hover:underline"
                  >
                    Mark all read
                  </button>
                </div>
                <div className="max-h-80 overflow-y-auto divide-y divide-slate-800/70">
                  {notifications.items.length === 0 ? (
                    <div className="p-4 text-xs text-slate-400 text-center">No notifications.</div>
                  ) : (
                    notifications.items.map((n) => (
                      <button
                        type="button"
                        disabled={n.is_read || !onMarkRead}
                        key={n.id}
                        onClick={() => onMarkRead(n.id)}
                        className={`w-full p-3 text-left text-xs transition-colors disabled:cursor-default ${
                          n.is_read ? "bg-transparent opacity-70" : "bg-slate-900/70 hover:bg-slate-800/70"
                        }`}
                      >
                        <span className="flex items-center justify-between gap-2 mb-1">
                          <span className="font-semibold text-slate-100">{n.title}</span>
                          <StatusBadge value={n.severity} />
                        </span>
                        <span className="block text-slate-300 leading-snug">{n.message}</span>
                        <span className="block text-[10px] text-slate-500 mt-1">
                          {n.created_at ? new Date(n.created_at).toLocaleString() : ""}
                        </span>
                      </button>
                    ))
                  )}
                </div>
              </div>
            )}
          </div>
        </div>
      </header>

      <div className="flex flex-1 pt-[68px]">
        {/* Persistent Command Sidebar */}
        <aside
          className={`fixed lg:static inset-y-0 left-0 z-30 w-64 pt-[76px] lg:pt-4 pb-6 px-3 bg-[#020617]/95 border-r border-slate-800/90 transform transition-transform duration-200 ${
            sidebarOpen ? "translate-x-0" : "-translate-x-full lg:translate-x-0"
          }`}
        >
          <div className="text-[10px] font-bold uppercase tracking-widest text-slate-500 px-3 mb-2">
            Emergency Command Modules
          </div>
          <nav className="space-y-1" aria-label="Emergency Command Modules">
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              const active = activePage === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  aria-current={active ? "page" : undefined}
                  onClick={() => {
                    onNavigate(item.id);
                    setSidebarOpen(false);
                  }}
                  className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium transition-all ${
                    active
                      ? "bg-gradient-to-r from-amber-500/20 to-orange-500/10 text-amber-300 border border-amber-500/40 shadow-sm"
                      : "text-slate-300 hover:bg-slate-800/60 hover:text-white border border-transparent"
                  }`}
                >
                  <Icon className={`w-4 h-4 shrink-0 ${active ? "text-amber-400" : "text-slate-400"}`} />
                  <span className="truncate">{item.label}</span>
                </button>
              );
            })}
          </nav>

          <div className="mt-6 mx-1 p-3 rounded-xl bg-slate-900/70 border border-slate-800 text-xs">
            <div className="font-semibold text-amber-300 mb-1">Safety &amp; Simulation Notice</div>
            <p className="text-slate-400 text-[11px] leading-relaxed">
              Simulated incidents, road closures, and GPS telemetry are clearly labelled. Consequential dispatches require Coordinator approval.
            </p>
          </div>
        </aside>

        {/* Main Workspace */}
        <main id="main-content" className="flex-1 min-w-0 p-4 sm:p-6 overflow-x-hidden">
          {children}
          <footer className="footer-bar mt-10 pt-4 pb-2 text-center text-xs text-slate-400">
            <div>
              <i className="bi bi-envelope-fill mr-1 text-amber-400" /> ops-support@aer-scls.local
              <span className="mx-3">•</span>
              <i className="bi bi-shield-check mr-1 text-amber-400" /> Intelligent Multi-Agent Coordination for Disaster Relief
            </div>
            <div className="text-[11px] text-slate-400 mt-1">
              AER-SCLS — Autonomous Emergency Response &amp; Supply Chain Logistics Swarm.
            </div>
          </footer>
        </main>
      </div>
    </div>
  );
}
