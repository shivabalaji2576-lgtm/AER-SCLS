import React, { useState } from "react";
import { Bot, CheckCircle2, Cpu, ShieldCheck, Wifi, WifiOff } from "lucide-react";
import { apiRequest } from "../api/client";
import LiveActivityFeed from "../components/LiveActivityFeed";
import StatusBadge from "../components/StatusBadge";

export default function AIModelControlPage({
  modelsStatus,
  agentsStatus = [],
  agentActivity = [],
  onRefresh,
}) {
  const [provider, setProvider] = useState(modelsStatus?.active_model?.provider || "ollama");
  const [modelName, setModelName] = useState(modelsStatus?.active_model?.model_name || "qwen2.5:7b");
  const [endpointUrl, setEndpointUrl] = useState(
    modelsStatus?.active_model?.endpoint_url || "http://localhost:11434"
  );
  const [testResult, setTestResult] = useState(null);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState("");

  const handleTest = async () => {
    setMessage("");
    try {
      const res = await apiRequest("/api/models/test", {
        method: "POST",
        body: { provider, model_name: modelName, endpoint_url: endpointUrl },
      });
      setTestResult(res);
    } catch (err) {
      setMessage(err.message);
    }
  };

  const handleApply = async (e) => {
    e.preventDefault();
    setSaving(true);
    setMessage("");
    try {
      await apiRequest("/api/models/select", {
        method: "POST",
        body: { provider, model_name: modelName, endpoint_url: endpointUrl },
      });
      setMessage(`Active model switched to ${provider}: ${modelName}.`);
      await onRefresh();
    } catch (err) {
      setMessage(err.message);
    } finally {
      setSaving(false);
    }
  };

  const active = modelsStatus?.active_model || {};
  const ollama = modelsStatus?.ollama || {};
  const metrics = modelsStatus?.metrics || {};
  const cloud = modelsStatus?.cloud_providers || {};

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-white flex items-center gap-2">
          <Cpu className="w-5 h-5 text-purple-400" /> AI Model Control Center &amp; Multi-Agent Diagnostics
        </h1>
        <p className="text-xs text-slate-400">
          Configure local open-weight Ollama models, optional cloud fallbacks, or deterministic rule execution. No paid keys required; secrets are never exposed.
        </p>
      </div>

      {message && (
        <div className="cmd-card p-3 border-amber-500/40 text-xs text-amber-200">{message}</div>
      )}

      {/* Top Status Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="cmd-card p-4">
          <div className="text-xs text-slate-400">Active Model &amp; Provider</div>
          <div className="text-base font-bold text-white mt-1">{active.model_name || "qwen2.5:7b"}</div>
          <div className="text-xs text-purple-300 mt-1">
            {active.provider || "ollama"} • {active.is_local ? "Local Execution" : "Cloud Execution"}
          </div>
        </div>
        <div className="cmd-card p-4">
          <div className="text-xs text-slate-400">Ollama Local Runtime</div>
          <div className="flex items-center gap-2 mt-1">
            {ollama.reachable ? (
              <span className="text-emerald-400 font-bold text-sm flex items-center gap-1">
                <Wifi className="w-4 h-4" /> Online ({ollama.models?.length || 0} installed)
              </span>
            ) : (
              <span className="text-amber-300 font-bold text-sm flex items-center gap-1">
                <WifiOff className="w-4 h-4" /> Offline (Auto-Fallback Ready)
              </span>
            )}
          </div>
          <div className="text-[11px] text-slate-400 mt-1 truncate">{ollama.endpoint}</div>
        </div>
        <div className="cmd-card p-4">
          <div className="text-xs text-slate-400">Execution Metrics</div>
          <div className="text-base font-bold text-white mt-1">
            {metrics.total_executions ?? 0} runs ({metrics.failed_executions ?? 0} failed)
          </div>
          <div className="text-xs text-blue-300 mt-1">
            Avg Response: {metrics.avg_response_ms ?? 0} ms
          </div>
        </div>
        <div className="cmd-card p-4">
          <div className="text-xs text-slate-400">Optional Cloud Credentials</div>
          <div className="text-xs text-slate-200 mt-1.5 space-y-1">
            <div>Gemini Key: {cloud.gemini_configured ? "Configured (Masked)" : "Not Set"}</div>
            <div>OpenAI Key: {cloud.openai_configured ? "Configured (Masked)" : "Not Set"}</div>
          </div>
        </div>
      </div>

      {/* Model Switcher + Connection Test */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        <form onSubmit={handleApply} className="cmd-card p-4 space-y-3">
          <h2 className="text-sm font-bold text-purple-300">Configure Active Reasoning Provider</h2>
          <div>
            <label className="text-xs text-slate-400">Provider</label>
            <select
              className="cmd-input mt-1"
              value={provider}
              onChange={(e) => {
                const p = e.target.value;
                setProvider(p);
                if (p === "deterministic") setModelName("deterministic-rules-v1");
                if (p === "ollama" && modelName === "deterministic-rules-v1") setModelName("qwen2.5:7b");
                if (p === "gemini") setModelName("gemini-2.0-flash");
                if (p === "openai") setModelName("gpt-4o-mini");
              }}
            >
              <option value="ollama">Local Open-Weight (Ollama)</option>
              <option value="deterministic">Deterministic Rule-Based Engine</option>
              <option value="gemini">Google Gemini (Optional Cloud)</option>
              <option value="openai">OpenAI (Optional Cloud)</option>
            </select>
          </div>
          <div>
            <label className="text-xs text-slate-400">Model Tag / Name</label>
            <select
              className="cmd-input mt-1"
              value={modelName}
              onChange={(e) => setModelName(e.target.value)}
            >
              {(modelsStatus?.catalog || []).map((m) => (
                <option key={m.model_name} value={m.model_name}>
                  {m.model_name} ({m.provider} • {m.model_type})
                </option>
              ))}
              {(ollama.models || []).map((om) => (
                <option key={om.name} value={om.name}>
                  {om.name} (Installed Local Ollama • {om.size_gb} GB)
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="text-xs text-slate-400">Local Endpoint URL</label>
            <input
              className="cmd-input mt-1"
              value={endpointUrl}
              onChange={(e) => setEndpointUrl(e.target.value)}
            />
          </div>
          <div className="flex gap-2">
            <button type="button" onClick={handleTest} className="cmd-btn-secondary flex-1">
              Test Connection
            </button>
            <button type="submit" disabled={saving} className="cmd-btn-primary flex-1">
              <CheckCircle2 className="w-4 h-4" /> Save Model
            </button>
          </div>

          {testResult && (
            <div
              className={`p-3 rounded-xl border text-xs ${
                testResult.ok
                  ? "bg-emerald-950/30 border-emerald-500/40 text-emerald-200"
                  : "bg-amber-950/30 border-amber-500/40 text-amber-200"
              }`}
            >
              <div className="font-bold">{testResult.ok ? "Connection Verified" : "Fallback Active"}</div>
              <div>{testResult.message}</div>
            </div>
          )}

          <div className="p-3 rounded-xl bg-slate-900/70 border border-slate-800 text-[11px] text-slate-400 space-y-1">
            <div className="font-semibold text-amber-300 flex items-center gap-1">
              <ShieldCheck className="w-3.5 h-3.5" /> License &amp; Deterministic Guardrails
            </div>
            <p>
              Arithmetic, inventory stock reservations, vehicle capacity validation, and route distance calculations always use deterministic Python/PuLP/Dijkstra logic — never LLM approximations.
            </p>
            <p>Active License Note: {active.license_info}</p>
          </div>
        </form>

        {/* 8-Agent Status Matrix */}
        <div className="lg:col-span-2 cmd-card p-4 space-y-3">
          <h2 className="text-sm font-bold text-white flex items-center gap-2">
            <Bot className="w-4 h-4 text-purple-400" /> 8-Agent Swarm Assignment &amp; Runtime Status
          </h2>
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="text-slate-400 border-b border-slate-800">
                <tr>
                  <th className="py-2">Agent</th>
                  <th className="py-2">Configured Model</th>
                  <th className="py-2">Last Mode</th>
                  <th className="py-2">Runs</th>
                  <th className="py-2">Latency</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {agentsStatus.map((ag) => (
                  <tr key={ag.agent_name}>
                    <td className="py-2.5">
                      <div className="font-bold text-purple-200">{ag.agent_name}</div>
                      <div className="text-[11px] text-slate-400">{ag.role}</div>
                    </td>
                    <td className="py-2.5 text-slate-300">
                      {ag.configured_provider}: {ag.configured_model}
                    </td>
                    <td className="py-2.5">
                      <StatusBadge value={ag.last_execution_mode} />
                    </td>
                    <td className="py-2.5">{ag.total_runs}</td>
                    <td className="py-2.5">{ag.last_latency_ms} ms</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      {/* Full Agent Execution Logs */}
      <div className="cmd-card p-4">
        <h2 className="text-sm font-bold text-purple-300 mb-3">
          Complete Agent Execution &amp; Decision Audit Log ({agentActivity.length})
        </h2>
        <LiveActivityFeed items={agentActivity} />
      </div>
    </div>
  );
}
