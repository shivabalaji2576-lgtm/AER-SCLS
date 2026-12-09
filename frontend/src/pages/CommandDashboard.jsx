import React from "react";
import {
  AlertTriangle,
  ArrowRight,
  Bot,
  Boxes,
  CheckCircle2,
  Clock,
  MapPin,
  PackageCheck,
  Radio,
  ShieldCheck,
  Truck,
  Users,
} from "lucide-react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import LiveActivityFeed from "../components/LiveActivityFeed";
import StatusBadge from "../components/StatusBadge";

const SEV_COLORS = {
  Critical: "#ef4444",
  High: "#f97316",
  Medium: "#facc15",
  Low: "#3b82f6",
};

const UTIL_COLORS = ["#22c55e", "#a855f7", "#3b82f6", "#facc15", "#ef4444"];

export default function CommandDashboard({
  summary,
  loading,
  error,
  onNavigate,
  onApproveWorkflow,
  approvingRunId,
}) {
  if (loading && !summary) {
    return (
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4 animate-pulse">
        {Array.from({ length: 8 }).map((_, i) => (
          <div key={i} className="cmd-card h-28 bg-slate-900/60" />
        ))}
      </div>
    );
  }

  if (error) {
    return (
      <div className="cmd-card p-6 border-red-500/50 text-red-300">
        Failed to load Emergency Command Center telemetry: {error}
      </div>
    );
  }

  const kpis = summary?.kpis || {};
  const charts = summary?.charts || {};
  const pendingApprovals = summary?.pending_approvals || [];

  const statCards = [
    {
      label: "Active Disasters",
      value: kpis.total_active_disasters ?? 0,
      icon: AlertTriangle,
      tone: "text-red-400 border-red-500/30",
      page: "disasters",
    },
    {
      label: "Critical Incidents",
      value: kpis.critical_incidents ?? 0,
      icon: AlertTriangle,
      tone: "text-red-300 border-red-500/40",
      page: "disasters",
    },
    {
      label: "Affected Locations",
      value: kpis.total_affected_locations ?? 0,
      icon: MapPin,
      tone: "text-orange-400 border-orange-500/30",
      page: "disasters",
    },
    {
      label: "People Affected",
      value: (kpis.total_people_affected ?? 0).toLocaleString(),
      icon: Users,
      tone: "text-amber-300 border-amber-500/30",
      page: "disasters",
    },
    {
      label: "Pending Relief Requests",
      value: kpis.active_emergency_requests ?? 0,
      icon: Radio,
      tone: "text-orange-300 border-orange-500/30",
      page: "requests",
    },
    {
      label: "Available Warehouses",
      value: kpis.available_warehouses ?? 0,
      icon: Boxes,
      tone: "text-blue-400 border-blue-500/30",
      page: "warehouses",
    },
    {
      label: "Available Vehicles",
      value: kpis.available_vehicles ?? 0,
      icon: Truck,
      tone: "text-emerald-400 border-emerald-500/30",
      page: "fleet",
    },
    {
      label: "Vehicles In Transit",
      value: kpis.vehicles_in_transit ?? 0,
      icon: Truck,
      tone: "text-blue-400 border-blue-500/30",
      page: "fleet",
    },
    {
      label: "Supplies In Stock",
      value: (kpis.available_warehouse_supplies ?? 0).toLocaleString(),
      icon: Boxes,
      tone: "text-blue-300 border-blue-500/30",
      page: "warehouses",
    },
    {
      label: "Low-Stock Shortages",
      value: kpis.critical_supply_shortages ?? 0,
      icon: AlertTriangle,
      tone: "text-yellow-400 border-yellow-500/30",
      page: "warehouses",
    },
    {
      label: "Active Deliveries",
      value: kpis.pending_deliveries ?? 0,
      icon: Clock,
      tone: "text-amber-400 border-amber-500/30",
      page: "deliveries",
    },
    {
      label: "Disrupted / Rerouted",
      value: kpis.delayed_or_disrupted_deliveries ?? 0,
      icon: AlertTriangle,
      tone: "text-orange-400 border-orange-500/30",
      page: "deliveries",
    },
    {
      label: "Completed Deliveries",
      value: kpis.completed_deliveries ?? 0,
      icon: PackageCheck,
      tone: "text-emerald-400 border-emerald-500/30",
      page: "deliveries",
    },
    {
      label: "Active AI Agents",
      value: kpis.active_ai_agents ?? 8,
      icon: Bot,
      tone: "text-purple-400 border-purple-500/40",
      page: "agents",
    },
  ];

  return (
    <div className="space-y-6">
      {/* Header Banner */}
      <div className="cmd-card p-5 flex flex-col lg:flex-row lg:items-center justify-between gap-4 border-amber-500/30">
        <div>
          <div className="flex flex-wrap items-center gap-2 mb-1">
            <h1 className="text-xl sm:text-2xl font-bold text-white">
              AER-SCLS Emergency Command Center
            </h1>
            <StatusBadge
              value={summary?.active_model?.provider === "ollama" ? "local_ollama" : "deterministic_fallback"}
              label={`Model: ${summary?.active_model?.model_name || "qwen2.5:7b"} (Auto-Fallback Ready)`}
            />
          </div>
          <p className="text-sm text-slate-300">
            Intelligent Multi-Agent Coordination for Disaster Relief — live disaster telemetry, deterministic resource allocation, and human-in-the-loop dispatch control.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => onNavigate("simulation")}
            className="cmd-btn-primary"
          >
            Open Disaster Simulation Lab <ArrowRight className="w-4 h-4" />
          </button>
          <button
            type="button"
            onClick={() => onNavigate("routes")}
            className="cmd-btn-secondary"
          >
            Live Map &amp; Routes
          </button>
        </div>
      </div>

      {/* Human Approval Queue (Mandatory Safeguard) */}
      {pendingApprovals.length > 0 && (
        <div className="cmd-card p-4 border-amber-400/60 bg-amber-950/20">
          <div className="flex items-center gap-2 text-amber-300 font-bold text-sm mb-3">
            <ShieldCheck className="w-5 h-5" />
            Human-in-the-Loop Dispatch Approval Required ({pendingApprovals.length})
          </div>
          <div className="space-y-2.5">
            {pendingApprovals.map((run) => (
              <div
                key={run.workflow_run_id}
                className="p-3 rounded-xl bg-slate-900/90 border border-slate-700 flex flex-col sm:flex-row sm:items-center justify-between gap-3"
              >
                <div>
                  <div className="text-sm font-semibold text-white">
                    Workflow {run.run_code} — Incident #{run.incident_id}
                  </div>
                  <div className="text-xs text-slate-300 mt-0.5">{run.explanation}</div>
                </div>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => onNavigate("requests")}
                    className="cmd-btn-secondary !py-1.5 text-xs"
                  >
                    Inspect Plan
                  </button>
                  <button
                    type="button"
                    disabled={approvingRunId === run.workflow_run_id}
                    onClick={() => onApproveWorkflow(run.workflow_run_id)}
                    className="cmd-btn-primary !py-1.5 text-xs"
                  >
                    <CheckCircle2 className="w-3.5 h-3.5" />
                    {approvingRunId === run.workflow_run_id ? "Dispatching..." : "Approve & Dispatch"}
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* 11 KPI Cards */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-6 gap-3.5">
        {statCards.map((card) => {
          const Icon = card.icon;
          return (
            <button
              key={card.label}
              type="button"
              onClick={() => onNavigate(card.page)}
              className={`cmd-card p-3.5 text-left hover:border-amber-400/70 transition-all border ${card.tone}`}
            >
              <div className="flex items-center justify-between mb-1.5">
                <span className="text-[11px] font-medium text-slate-400 leading-tight">
                  {card.label}
                </span>
                <Icon className="w-4 h-4 shrink-0" />
              </div>
              <div className="text-xl sm:text-2xl font-bold text-white">{card.value}</div>
            </button>
          );
        })}
      </div>

      {/* Live AI Feed + Demand vs Availability + Severity */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-5">
        <div className="xl:col-span-2 space-y-5">
          {/* Chart 6: Supply Demand vs Availability */}
          <div className="cmd-card p-4">
            <h2 className="text-sm font-bold text-slate-200 mb-3">
              Supply Demand vs. Available Warehouse Inventory
            </h2>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={charts.demand_vs_availability || []}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                  <XAxis dataKey="category" stroke="#94a3b8" fontSize={11} />
                  <YAxis stroke="#94a3b8" fontSize={11} />
                  <Tooltip
                    contentStyle={{ backgroundColor: "#0f172a", borderColor: "#334155", color: "#f8fafc" }}
                  />
                  <Legend />
                  <Bar dataKey="demand" name="Requested Demand" fill="#f97316" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="available" name="Available Stock" fill="#3b82f6" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* Charts 1 & 2 & 3 */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div className="cmd-card p-4">
              <h3 className="text-xs font-bold text-slate-200 mb-2">1. Disasters by Severity</h3>
              <div className="h-48">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={charts.incidents_by_severity || []}>
                    <XAxis dataKey="severity" stroke="#94a3b8" fontSize={10} />
                    <YAxis stroke="#94a3b8" fontSize={10} allowDecimals={false} />
                    <Tooltip contentStyle={{ backgroundColor: "#0f172a", borderColor: "#334155" }} />
                    <Bar dataKey="count" radius={[4, 4, 0, 0]}>
                      {(charts.incidents_by_severity || []).map((entry) => (
                        <Cell key={entry.severity} fill={SEV_COLORS[entry.severity] || "#3b82f6"} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="cmd-card p-4">
              <h3 className="text-xs font-bold text-slate-200 mb-2">2. Supply Distribution</h3>
              <div className="h-48">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={charts.supply_distribution || []}
                      dataKey="requested"
                      nameKey="category"
                      outerRadius={64}
                      innerRadius={30}
                    >
                      {(charts.supply_distribution || []).map((_, idx) => (
                        <Cell key={idx} fill={UTIL_COLORS[idx % UTIL_COLORS.length]} />
                      ))}
                    </Pie>
                    <Tooltip contentStyle={{ backgroundColor: "#0f172a", borderColor: "#334155" }} />
                  </PieChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="cmd-card p-4">
              <h3 className="text-xs font-bold text-slate-200 mb-2">3. Vehicle Utilization</h3>
              <div className="h-48">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={charts.vehicle_utilization || []}
                      dataKey="count"
                      nameKey="status"
                      outerRadius={64}
                      innerRadius={30}
                    >
                      {(charts.vehicle_utilization || []).map((_, idx) => (
                        <Cell key={idx} fill={UTIL_COLORS[idx % UTIL_COLORS.length]} />
                      ))}
                    </Pie>
                    <Tooltip contentStyle={{ backgroundColor: "#0f172a", borderColor: "#334155" }} />
                  </PieChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>
        </div>

        {/* Live AI Swarm Feed */}
        <div className="cmd-card p-4 border-purple-500/30">
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-sm font-bold text-purple-300 flex items-center gap-2">
              <Bot className="w-4 h-4" /> Live AI Swarm Activity Feed
            </h2>
            <button
              type="button"
              onClick={() => onNavigate("models")}
              className="text-xs text-purple-300 hover:underline"
            >
              View All
            </button>
          </div>
          <LiveActivityFeed items={summary?.activity_feed || []} />
        </div>
      </div>

      {/* Charts 4, 5, 7 */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="cmd-card p-4">
          <div className="flex items-center justify-between mb-2">
            <h3 className="text-xs font-bold text-slate-200">4. Delivery Completion Rate</h3>
            <span className="text-sm font-bold text-emerald-400">
              {charts.delivery_completion?.completion_pct ?? 0}%
            </span>
          </div>
          <div className="h-48">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={charts.delivery_completion?.breakdown || []}>
                <XAxis dataKey="status" stroke="#94a3b8" fontSize={10} />
                <YAxis stroke="#94a3b8" fontSize={10} allowDecimals={false} />
                <Tooltip contentStyle={{ backgroundColor: "#0f172a", borderColor: "#334155" }} />
                <Bar dataKey="count" fill="#22c55e" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="cmd-card p-4">
          <h3 className="text-xs font-bold text-slate-200 mb-2">5. Warehouse Inventory Levels</h3>
          <div className="h-48">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={charts.warehouse_inventory || []}>
                <XAxis dataKey="warehouse" stroke="#94a3b8" fontSize={10} />
                <YAxis stroke="#94a3b8" fontSize={10} />
                <Tooltip contentStyle={{ backgroundColor: "#0f172a", borderColor: "#334155" }} />
                <Bar dataKey="available" name="Available" stackId="a" fill="#3b82f6" />
                <Bar dataKey="reserved" name="Reserved" stackId="a" fill="#f59e0b" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="cmd-card p-4">
          <h3 className="text-xs font-bold text-slate-200 mb-2">7. Incident Response Latency Timeline</h3>
          <div className="h-48">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={charts.response_timeline || []}>
                <XAxis dataKey="time" stroke="#94a3b8" fontSize={10} />
                <YAxis stroke="#94a3b8" fontSize={10} />
                <Tooltip contentStyle={{ backgroundColor: "#0f172a", borderColor: "#334155" }} />
                <Area
                  type="monotone"
                  dataKey="latency_ms"
                  name="Agent Latency (ms)"
                  stroke="#a855f7"
                  fill="#a855f7"
                  fillOpacity={0.25}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    </div>
  );
}
