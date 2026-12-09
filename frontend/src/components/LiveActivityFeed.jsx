import React from "react";
import { Bot, Cpu, ShieldCheck } from "lucide-react";
import StatusBadge from "./StatusBadge";

const MODE_LABELS = {
  local_ollama: "Local AI (Ollama)",
  cloud_api: "Cloud AI",
  deterministic_fallback: "Deterministic Fallback",
};

export default function LiveActivityFeed({ items = [], compact = false }) {
  if (!items.length) {
    return (
      <div className="text-sm text-slate-400 py-8 text-center">
        No AI agent activity recorded yet. Trigger an analysis or run a Disaster Simulation.
      </div>
    );
  }

  return (
    <div className="space-y-3 max-h-[430px] overflow-y-auto pr-1">
      {items.map((item) => (
        <div
          key={item.id}
          className="p-3 rounded-xl bg-slate-900/75 border border-purple-500/25 hover:border-purple-400/60 transition-colors"
        >
          <div className="flex flex-wrap items-center justify-between gap-2 mb-1">
            <div className="flex items-center gap-2">
              <span className="p-1.5 rounded-lg bg-purple-500/20 text-purple-300">
                <Bot className="w-3.5 h-3.5" />
              </span>
              <span className="text-sm font-semibold text-purple-200">{item.agent_name}</span>
            </div>
            <div className="flex items-center gap-2">
              <StatusBadge
                value={item.execution_mode}
                label={MODE_LABELS[item.execution_mode] || item.execution_mode}
              />
              <span className="text-[11px] text-slate-400">{item.latency_ms} ms</span>
            </div>
          </div>
          <p className="text-xs text-slate-200 leading-relaxed">{item.summary}</p>
          {!compact && item.reasoning && (
            <p className="text-[11px] text-slate-400 mt-1 flex items-start gap-1">
              <ShieldCheck className="w-3.5 h-3.5 text-amber-400 shrink-0 mt-0.5" />
              <span>{item.reasoning}</span>
            </p>
          )}
          <div className="flex items-center justify-between mt-1.5 text-[10px] text-slate-500">
            <span className="inline-flex items-center gap-1">
              <Cpu className="w-3 h-3" /> {item.model_used}
            </span>
            <span>{item.created_at ? new Date(item.created_at).toLocaleTimeString() : ""}</span>
          </div>
        </div>
      ))}
    </div>
  );
}
