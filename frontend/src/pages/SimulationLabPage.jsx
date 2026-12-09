import React, { useState } from "react";
import {
  AlertOctagon,
  ArrowRight,
  ArrowUpCircle,
  Bot,
  CheckCircle2,
  CloudLightning,
  Droplets,
  FlaskConical,
  Mountain,
  Pause,
  Pill,
  Play,
  PlusCircle,
  RotateCcw,
  Route,
  TrendingUp,
  Waves,
} from "lucide-react";
import { apiRequest } from "../api/client";
import StatusBadge from "../components/StatusBadge";

export default function SimulationLabPage({
  simEvents = [],
  simPaused = false,
  onRefresh,
  onNavigate,
  onApproveWorkflow,
}) {
  const [busyAction, setBusyAction] = useState(null);
  const [lastResult, setLastResult] = useState(null);
  const [error, setError] = useState("");
  const [floodPop, setFloodPop] = useState({ a: 500, b: 300, c: 200 });

  const runSim = async (actionKey, path, body = undefined) => {
    setBusyAction(actionKey);
    setError("");
    try {
      const res = await apiRequest(path, {
        method: "POST",
        body,
      });
      setLastResult({ actionKey, res });
      await onRefresh();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusyAction(null);
    }
  };

  const simButtons = [
    {
      key: "flood",
      label: "1. Simulate Flood (3 Villages)",
      desc: "Village A (500 Critical), B (300 High), C (200 Medium). Runs all 8 agents and stages relief orders.",
      icon: Waves,
      cls: "border-red-500/50 hover:border-red-400 bg-red-950/20",
      onClick: () =>
        runSim("flood", "/api/simulation/flood", {
          village_a_pop: parseInt(floodPop.a, 10) || 500,
          village_b_pop: parseInt(floodPop.b, 10) || 300,
          village_c_pop: parseInt(floodPop.c, 10) || 200,
        }),
    },
    {
      key: "cyclone",
      label: "2. Simulate Cyclone",
      desc: "Bay cyclone landfall affecting 650 coastal residents with high-wind weather snapshot.",
      icon: CloudLightning,
      cls: "border-orange-500/40 hover:border-orange-400 bg-orange-950/20",
      onClick: () => runSim("cyclone", "/api/simulation/cyclone"),
    },
    {
      key: "earthquake",
      label: "3. Simulate Earthquake",
      desc: "Seismic incident prioritizing First-Aid Kits and Medical Equipment.",
      icon: AlertOctagon,
      cls: "border-orange-500/40 hover:border-orange-400 bg-orange-950/20",
      onClick: () => runSim("earthquake", "/api/simulation/earthquake"),
    },
    {
      key: "landslide",
      label: "4. Simulate Landslide",
      desc: "Hill corridor cut-off incident with partial access constraints.",
      icon: Mountain,
      cls: "border-yellow-500/40 hover:border-yellow-400 bg-yellow-950/20",
      onClick: () => runSim("landslide", "/api/simulation/landslide"),
    },
    {
      key: "road-blockage",
      label: "5. Block a Road",
      desc: "Blocks NH-16 corridor, triggers Route Agent recalculation & Fleet check.",
      icon: Route,
      cls: "border-red-500/40 hover:border-red-400 bg-red-950/20",
      onClick: () => runSim("road-blockage", "/api/simulation/road-blockage", {}),
    },
    {
      key: "vehicle-breakdown",
      label: "6. Vehicle Breakdown",
      desc: "Marks active vehicle Unavailable, triggers Fleet Agent replacement & Dispatch update.",
      icon: AlertOctagon,
      cls: "border-red-500/40 hover:border-red-400 bg-red-950/20",
      onClick: () => runSim("vehicle-breakdown", "/api/simulation/vehicle-breakdown", {}),
    },
    {
      key: "medicine-shortage",
      label: "7. Medicine Shortage",
      desc: "Depletes primary hub medicine stock & triggers Inventory Agent alternative search.",
      icon: Pill,
      cls: "border-yellow-500/40 hover:border-yellow-400 bg-yellow-950/20",
      onClick: () =>
        runSim("medicine-shortage", "/api/simulation/medicine-shortage", {
          shortage_reduction_pct: 90,
        }),
    },
    {
      key: "increase-population",
      label: "8. Increase Affected Population",
      desc: "Escalates affected population (+250) and recalculates Demand & Inventory.",
      icon: TrendingUp,
      cls: "border-purple-500/40 hover:border-purple-400 bg-purple-950/20",
      onClick: () =>
        runSim("increase-population", "/api/simulation/increase-population", {
          additional_population: 250,
        }),
    },
    {
      key: "increase-severity",
      label: "8b. Increase Incident Severity",
      desc: "Escalates active incident severity (e.g., High → Critical) and re-evaluates swarm.",
      icon: ArrowUpCircle,
      cls: "border-red-500/40 hover:border-red-400 bg-red-950/20",
      onClick: () => runSim("increase-severity", "/api/simulation/increase-severity", {}),
    },
    {
      key: "new-request",
      label: "9. Create Emergency Request",
      desc: "Injects a new outpost emergency request and runs full AI prioritization.",
      icon: PlusCircle,
      cls: "border-blue-500/40 hover:border-blue-400 bg-blue-950/20",
      onClick: () => runSim("new-request", "/api/simulation/new-request"),
    },
    {
      key: "complete-deliveries",
      label: "10. Complete Delivery Tracking",
      desc: "Completes simulated GPS tracking on active dispatches and releases vehicles to standby.",
      icon: CheckCircle2,
      cls: "border-emerald-500/40 hover:border-emerald-400 bg-emerald-950/20",
      onClick: () =>
        runSim("complete-deliveries", "/api/simulation/advance-deliveries?complete_all=true"),
    },
    {
      key: "pause",
      label: simPaused ? "Resume Simulation" : "Pause Simulation",
      desc: simPaused
        ? "Simulation telemetry ticks are currently paused. Click to resume."
        : "Pauses automated simulated delivery movement steps.",
      icon: simPaused ? Play : Pause,
      cls: "border-amber-500/40 hover:border-amber-300 bg-amber-950/20",
      onClick: () => runSim("pause", `/api/simulation/pause?paused=${!simPaused}`),
    },
    {
      key: "reset",
      label: "11. Reset Simulation",
      desc: "Restores clean initial demo dataset (warehouses, fleet, clear corridors).",
      icon: RotateCcw,
      cls: "border-slate-600 hover:border-amber-400 bg-slate-900/80",
      onClick: () => runSim("reset", "/api/simulation/reset"),
    },
  ];

  const trace =
    lastResult?.res?.workflow?.state?.execution_trace ||
    lastResult?.res?.replan?.state?.execution_trace ||
    [];
  const pendingRunId =
    lastResult?.res?.workflow?.status === "Awaiting Approval"
      ? lastResult.res.workflow.workflow_run_id
      : null;

  return (
    <div className="space-y-6">
      <div className="cmd-card p-5 border-amber-500/40 flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-white flex items-center gap-2">
            <FlaskConical className="w-5 h-5 text-amber-400" /> Disaster Simulation Lab (Hackathon Demo Control)
          </h1>
          <p className="text-xs text-slate-300 mt-1">
            Every button below executes real backend database mutations, OR-Tools/PuLP &amp; Dijkstra optimizations, and the 8-agent LangGraph workflow.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2 text-xs bg-slate-900/80 p-2.5 rounded-xl border border-slate-800">
          <Droplets className="w-4 h-4 text-blue-400" />
          <span className="text-slate-400">Flood Village Pops:</span>
          <input
            type="number"
            className="cmd-input !w-16 !py-1 text-center"
            value={floodPop.a}
            onChange={(e) => setFloodPop({ ...floodPop, a: e.target.value })}
            title="Village A (Critical)"
          />
          <input
            type="number"
            className="cmd-input !w-16 !py-1 text-center"
            value={floodPop.b}
            onChange={(e) => setFloodPop({ ...floodPop, b: e.target.value })}
            title="Village B (High)"
          />
          <input
            type="number"
            className="cmd-input !w-16 !py-1 text-center"
            value={floodPop.c}
            onChange={(e) => setFloodPop({ ...floodPop, c: e.target.value })}
            title="Village C (Medium)"
          />
        </div>
      </div>

      {error && (
        <div className="cmd-card p-3 border-red-500/60 text-xs text-red-300">{error}</div>
      )}

      {/* 10 Interactive Simulation Controls */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5 gap-3.5">
        {simButtons.map((b) => {
          const Icon = b.icon;
          const isBusy = busyAction === b.key;
          return (
            <button
              key={b.key}
              type="button"
              disabled={Boolean(busyAction)}
              onClick={b.onClick}
              className={`cmd-card p-4 text-left border transition-all hover:scale-[1.01] disabled:opacity-60 ${b.cls}`}
            >
              <div className="flex items-center justify-between mb-2">
                <Icon className="w-5 h-5 text-amber-300" />
                {isBusy && (
                  <span className="text-[10px] text-amber-300 font-semibold animate-pulse">
                    Running...
                  </span>
                )}
              </div>
              <div className="text-sm font-bold text-white mb-1">{b.label}</div>
              <p className="text-[11px] text-slate-400 leading-relaxed">{b.desc}</p>
            </button>
          );
        })}
      </div>

      {/* Live Pipeline Result + Human Approval Trigger */}
      {lastResult && (
        <div className="cmd-card p-5 border-purple-500/40 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <div className="text-xs uppercase tracking-wider text-purple-300 font-bold">
                Simulation Execution Result — {lastResult.actionKey}
              </div>
              <div className="text-sm text-white mt-0.5">
                {lastResult.res.workflow?.explanation ||
                  lastResult.res.replan?.explanation ||
                  lastResult.res.message ||
                  "Simulation applied to database."}
              </div>
            </div>
            <div className="flex flex-wrap gap-2">
              {pendingRunId && (
                <button
                  type="button"
                  onClick={async () => {
                    await onApproveWorkflow(pendingRunId);
                    setLastResult((prev) =>
                      prev
                        ? {
                            ...prev,
                            res: {
                              ...prev.res,
                              workflow: {
                                ...prev.res.workflow,
                                status: "Completed",
                                explanation: "Coordinator approved & dispatched delivery orders!",
                              },
                            },
                          }
                        : prev
                    );
                  }}
                  className="cmd-btn-primary"
                >
                  <CheckCircle2 className="w-4 h-4" /> Approve &amp; Dispatch Orders
                </button>
              )}
              <button
                type="button"
                onClick={() => onNavigate("routes")}
                className="cmd-btn-secondary"
              >
                Inspect on Live Map <ArrowRight className="w-4 h-4" />
              </button>
            </div>
          </div>

          {trace.length > 0 && (
            <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-3">
              {trace.map((step, i) => (
                <div
                  key={i}
                  className="p-3 rounded-xl bg-slate-900/90 border border-purple-500/30 text-xs space-y-1.5"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-bold text-purple-300 flex items-center gap-1">
                      <Bot className="w-3.5 h-3.5" /> {step.agent_name}
                    </span>
                    <span className="text-[10px] text-slate-400">{step.latency_ms} ms</span>
                  </div>
                  <StatusBadge value={step.execution_mode} />
                  <p className="text-slate-200 leading-snug">{step.summary}</p>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Simulation Audit Log */}
      <div className="cmd-card p-4">
        <h2 className="text-sm font-bold text-white mb-3">Simulation Event History</h2>
        <div className="space-y-2 max-h-64 overflow-y-auto text-xs">
          {simEvents.length === 0 ? (
            <div className="text-slate-500">No simulation drills run yet in this session.</div>
          ) : (
            simEvents.map((ev) => (
              <div
                key={ev.id}
                className="p-2.5 rounded-xl bg-slate-900/70 border border-slate-800 flex flex-wrap justify-between gap-2"
              >
                <div>
                  <span className="font-bold text-amber-300 uppercase mr-2">[{ev.event_type}]</span>
                  <span className="font-semibold text-white">{ev.title}</span>
                  <div className="text-slate-400">{ev.description}</div>
                </div>
                <span className="text-[11px] text-slate-500">
                  {ev.created_at ? new Date(ev.created_at).toLocaleTimeString() : ""}
                </span>
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
}
