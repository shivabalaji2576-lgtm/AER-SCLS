import React from "react";

const BADGE_CLASSES = {
  Critical: "bg-red-500/20 text-red-300 border-red-500/50",
  critical: "bg-red-500/20 text-red-300 border-red-500/50",
  Blocked: "bg-red-500/20 text-red-300 border-red-500/50",
  Breakdown: "bg-red-500/20 text-red-300 border-red-500/50",
  Unavailable: "bg-red-500/20 text-red-300 border-red-500/50",
  Cancelled: "bg-red-500/20 text-red-300 border-red-500/50",

  High: "bg-orange-500/20 text-orange-300 border-orange-500/50",
  high: "bg-orange-500/20 text-orange-300 border-orange-500/50",
  Responding: "bg-orange-500/20 text-orange-300 border-orange-500/50",
  Active: "bg-red-500/20 text-red-300 border-red-500/50",
  Rerouted: "bg-orange-500/20 text-orange-300 border-orange-500/50",
  "Pending Approval": "bg-amber-500/20 text-amber-300 border-amber-500/50",
  "Awaiting Approval": "bg-amber-500/20 text-amber-300 border-amber-500/50",

  Medium: "bg-yellow-500/20 text-yellow-300 border-yellow-500/50",
  warning: "bg-yellow-500/20 text-yellow-300 border-yellow-500/50",
  Pending: "bg-yellow-500/20 text-yellow-300 border-yellow-500/50",
  Assigned: "bg-yellow-500/20 text-yellow-300 border-yellow-500/50",
  Delayed: "bg-yellow-500/20 text-yellow-300 border-yellow-500/50",

  Delivered: "bg-emerald-500/20 text-emerald-300 border-emerald-500/50",
  Completed: "bg-emerald-500/20 text-emerald-300 border-emerald-500/50",
  Available: "bg-emerald-500/20 text-emerald-300 border-emerald-500/50",
  Operational: "bg-emerald-500/20 text-emerald-300 border-emerald-500/50",
  Clear: "bg-emerald-500/20 text-emerald-300 border-emerald-500/50",
  Approved: "bg-emerald-500/20 text-emerald-300 border-emerald-500/50",
  Resolved: "bg-emerald-500/20 text-emerald-300 border-emerald-500/50",
  success: "bg-emerald-500/20 text-emerald-300 border-emerald-500/50",

  Low: "bg-blue-500/20 text-blue-300 border-blue-500/50",
  info: "bg-blue-500/20 text-blue-300 border-blue-500/50",
  Dispatched: "bg-blue-500/20 text-blue-300 border-blue-500/50",
  "In Transit": "bg-blue-500/20 text-blue-300 border-blue-500/50",
  Allocated: "bg-blue-500/20 text-blue-300 border-blue-500/50",

  Analyzing: "bg-purple-500/20 text-purple-300 border-purple-500/50",
  ai: "bg-purple-500/20 text-purple-300 border-purple-500/50",
  local_ollama: "bg-purple-500/20 text-purple-300 border-purple-500/50",
  cloud_api: "bg-purple-500/20 text-purple-300 border-purple-500/50",
  deterministic_fallback: "bg-indigo-500/20 text-indigo-300 border-indigo-500/50",
};

export default function StatusBadge({ value, label }) {
  const cls =
    BADGE_CLASSES[value] || "bg-slate-700/40 text-slate-300 border-slate-600/50";
  return (
    <span
      className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold border ${cls}`}
    >
      {label || value}
    </span>
  );
}
