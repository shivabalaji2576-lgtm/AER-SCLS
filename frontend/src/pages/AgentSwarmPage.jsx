import React, { useState } from "react";
import { ArrowRight, Bot, GitBranch, ShieldCheck } from "lucide-react";
import StatusBadge from "../components/StatusBadge";

const PIPELINE_STEPS = [
  { key: "Disaster Detection Agent", num: 1, tag: "Weather + Imagery" },
  { key: "Situation Analysis Agent", num: 2, tag: "Population & Urgency" },
  { key: "Demand Prediction Agent", num: 3, tag: "Deterministic Rules" },
  { key: "Inventory Management Agent", num: 4, tag: "Stock & Reservations" },
  { key: "Route Optimization Agent", num: 5, tag: "Dijkstra + OSRM" },
  { key: "Fleet Allocation Agent", num: 6, tag: "Capacity & Availability" },
  { key: "Human Approval Gate", num: "H", tag: "Coordinator Auth" },
  { key: "Dispatch Agent", num: 7, tag: "Order Generation" },
  { key: "Monitoring & Feedback Agent", num: 8, tag: "Disruption Replan" },
];

export default function AgentSwarmPage({
  agentsStatus = [],
  agentActivity = [],
  workflows = [],
  onApproveWorkflow,
}) {
  const [agentFilter, setAgentFilter] = useState("");
  const [selectedExec, setSelectedExec] = useState(null);

  const statusMap = Object.fromEntries(agentsStatus.map((a) => [a.agent_name, a]));
  const filteredExecs = agentFilter
    ? agentActivity.filter((e) => e.agent_name === agentFilter)
    : agentActivity;
  const inspected = selectedExec || filteredExecs[0] || null;
  const latestRun = workflows[0] || null;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-white flex items-center gap-2">
          <Bot className="w-5 h-5 text-purple-400" /> Multi-Agent Orchestration &amp; Execution History
        </h1>
        <p className="text-xs text-slate-300 mt-0.5">
          Visual LangGraph pipeline across all eight specialized AER-SCLS agents, conditional escalations, and complete input/output/explanation audit logs.
        </p>
      </div>

      {/* Visual Workflow Diagram */}
      <section aria-label="Visual LangGraph Agent Pipeline" className="cmd-card p-5 border-purple-500/30 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-sm font-bold text-purple-300 flex items-center gap-2">
            <GitBranch className="w-4 h-4" /> Central LangGraph Swarm Pipeline
          </h2>
          {latestRun && (
            <div className="flex items-center gap-2 text-xs">
              <span className="text-slate-300">Latest Run: <strong className="text-white">{latestRun.run_code}</strong></span>
              <StatusBadge value={latestRun.status} />
              {latestRun.status === "Awaiting Approval" && onApproveWorkflow && (
                <button
                  type="button"
                  onClick={() => onApproveWorkflow(latestRun.id)}
                  className="cmd-btn-primary !py-1 !px-2.5 text-xs"
                >
                  Approve Dispatch
                </button>
              )}
            </div>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {PIPELINE_STEPS.map((step, idx) => {
            const st = statusMap[step.key];
            const isHuman = step.key === "Human Approval Gate";
            return (
              <React.Fragment key={step.key}>
                <button
                  type="button"
                  onClick={() => !isHuman && setAgentFilter(agentFilter === step.key ? "" : step.key)}
                  className={`p-3 rounded-xl border text-left min-w-[155px] flex-1 transition-all ${
                    isHuman
                      ? "bg-amber-950/30 border-amber-500/50"
                      : agentFilter === step.key
                      ? "bg-purple-950/40 border-purple-400"
                      : "bg-slate-900/80 border-slate-800 hover:border-purple-400/60"
                  }`}
                >
                  <div className="flex items-center justify-between gap-1 mb-1">
                    <span className="text-[10px] font-bold px-1.5 py-0.5 rounded bg-slate-800 text-amber-300">
                      {isHuman ? "GATE" : `AGENT ${step.num}`}
                    </span>
                    {st && <StatusBadge value={st.last_status} />}
                  </div>
                  <div className="text-xs font-bold text-white leading-tight">{step.key}</div>
                  <div className="text-[10px] text-slate-400 mt-1">{step.tag}</div>
                  {st && (
                    <div className="text-[10px] text-purple-300 mt-1">
                      {st.total_runs} runs • {st.last_latency_ms} ms
                    </div>
                  )}
                </button>
                {idx < PIPELINE_STEPS.length - 1 && (
                  <ArrowRight className="w-4 h-4 text-slate-500 shrink-0 hidden sm:block" />
                )}
              </React.Fragment>
            );
          })}
        </div>

        {/* Conditional Transitions Legend */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3 pt-2 text-[11px]">
          <div className="p-2.5 rounded-xl bg-slate-900/70 border border-yellow-500/30 text-slate-300">
            <strong className="text-yellow-300">Conditional Branch 1:</strong> If inventory shortages remain after primary warehouse search → triggers <code>inventory_escalation</code> &amp; secondary hub search.
          </div>
          <div className="p-2.5 rounded-xl bg-slate-900/70 border border-red-500/30 text-slate-300">
            <strong className="text-red-300">Conditional Branch 2:</strong> If zero operational vehicles meet cargo capacity → triggers <code>coordinator_escalation</code> &amp; halts dispatch.
          </div>
          <div className="p-2.5 rounded-xl bg-slate-900/70 border border-orange-500/30 text-slate-300">
            <strong className="text-orange-300">Conditional Branch 3:</strong> On road blockage or vehicle breakdown → Monitoring triggers <code>Route + Fleet</code> replanning automatically.
          </div>
        </div>
      </section>

      {/* Execution History + Inspector */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        <div className="lg:col-span-2 cmd-card p-4 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-sm font-bold text-white">
              Agent Execution History ({filteredExecs.length})
            </h2>
            <select
              aria-label="Filter agent executions"
              className="cmd-input w-auto text-xs"
              value={agentFilter}
              onChange={(e) => setAgentFilter(e.target.value)}
            >
              <option value="">All 8 Agents</option>
              {agentsStatus.map((a) => (
                <option key={a.agent_name} value={a.agent_name}>
                  {a.agent_name}
                </option>
              ))}
            </select>
          </div>
          <div className="overflow-x-auto max-h-[460px] overflow-y-auto">
            <table className="w-full text-xs text-left">
              <thead className="text-slate-300 border-b border-slate-800 sticky top-0 bg-[#020617]">
                <tr>
                  <th className="py-2">Agent</th>
                  <th className="py-2">Status &amp; Mode</th>
                  <th className="py-2">Explanation Summary</th>
                  <th className="py-2">Time</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {filteredExecs.map((ex) => (
                  <tr
                    key={ex.id}
                    onClick={() => setSelectedExec(ex)}
                    className={`cursor-pointer transition-colors ${
                      inspected?.id === ex.id ? "bg-purple-950/30" : "hover:bg-slate-900/60"
                    }`}
                  >
                    <td className="py-2.5 pr-2">
                      <div className="font-bold text-purple-200">{ex.agent_name}</div>
                      <div className="text-[10px] text-slate-400">{ex.model_used} • {ex.latency_ms} ms</div>
                    </td>
                    <td className="py-2.5 pr-2 space-y-1">
                      <div><StatusBadge value={ex.status} /></div>
                      <div><StatusBadge value={ex.execution_mode} /></div>
                    </td>
                    <td className="py-2.5 pr-2 text-slate-200 max-w-xs">{ex.summary}</td>
                    <td className="py-2.5 text-[11px] text-slate-400 whitespace-nowrap">
                      {ex.created_at ? new Date(ex.created_at).toLocaleTimeString() : ""}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="cmd-card p-4 space-y-3 border-purple-500/30">
          <h2 className="text-sm font-bold text-purple-300 flex items-center gap-1.5">
            <ShieldCheck className="w-4 h-4 text-amber-400" /> Execution Record Inspector
          </h2>
          {!inspected ? (
            <div className="text-xs text-slate-400">
              Select any agent execution row to inspect structured inputs, outputs, and decision reasoning.
            </div>
          ) : (
            <div className="space-y-3 text-xs">
              <div>
                <div className="font-bold text-white text-sm">{inspected.agent_name}</div>
                <div className="text-slate-400">
                  {inspected.created_at ? new Date(inspected.created_at).toLocaleString() : ""}
                </div>
              </div>
              <div className="p-2.5 rounded-xl bg-slate-900 border border-slate-800">
                <div className="font-semibold text-amber-300 mb-1">Decision Explanation</div>
                <div className="text-slate-200">{inspected.summary}</div>
                {inspected.reasoning && (
                  <div className="text-slate-400 mt-1">{inspected.reasoning}</div>
                )}
              </div>
              <div>
                <div className="font-semibold text-blue-300 mb-1">Input Payload</div>
                <pre className="p-2 rounded-xl bg-slate-950 border border-slate-800 text-[11px] text-slate-300 overflow-x-auto max-h-28">
                  {JSON.stringify(inspected.input_summary || {}, null, 2)}
                </pre>
              </div>
              <div>
                <div className="font-semibold text-emerald-300 mb-1">Structured Output</div>
                <pre className="p-2 rounded-xl bg-slate-950 border border-slate-800 text-[11px] text-slate-300 overflow-x-auto max-h-48">
                  {JSON.stringify(inspected.output_json || {}, null, 2)}
                </pre>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
