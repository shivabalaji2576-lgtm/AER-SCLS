import React, { useState } from "react";
import { CheckCircle2, Plus, Radio, Search, XCircle } from "lucide-react";
import { apiRequest } from "../api/client";
import StatusBadge from "../components/StatusBadge";

export default function SupplyRequestsPage({ requests = [], incidents = [], onRefresh }) {
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [priorityFilter, setPriorityFilter] = useState("");
  const [sortBy, setSortBy] = useState("newest");
  const [busyId, setBusyId] = useState(null);
  const [message, setMessage] = useState("");
  const [form, setForm] = useState({
    incident_id: incidents[0]?.id || 1,
    destination_name: "",
    destination_lat: "16.82",
    destination_lng: "81.53",
    population_affected: "250",
    priority: "High",
    notes: "",
  });

  const prioRank = { Critical: 0, High: 1, Medium: 2, Low: 3 };
  const filtered = requests
    .filter((r) => {
      const matchSearch =
        !search ||
        r.destination_name.toLowerCase().includes(search.toLowerCase()) ||
        r.request_code.toLowerCase().includes(search.toLowerCase());
      const matchStatus = !statusFilter || r.status === statusFilter;
      const matchPrio = !priorityFilter || r.priority === priorityFilter;
      return matchSearch && matchStatus && matchPrio;
    })
    .sort((a, b) => {
      if (sortBy === "priority") return (prioRank[a.priority] ?? 9) - (prioRank[b.priority] ?? 9);
      if (sortBy === "population") return b.population_affected - a.population_affected;
      return b.id - a.id;
    });

  const handlePriorityChange = async (id, priority) => {
    try {
      await apiRequest(`/api/supply-requests/${id}`, {
        method: "PUT",
        body: { priority },
      });
      await onRefresh();
    } catch (err) {
      setMessage(err.message);
    }
  };

  const handleCreate = async (e) => {
    e.preventDefault();
    setMessage("");
    try {
      const created = await apiRequest("/api/supply-requests", {
        method: "POST",
        body: {
          incident_id: parseInt(form.incident_id || incidents[0]?.id || 1, 10),
          destination_name: form.destination_name,
          destination_lat: parseFloat(form.destination_lat),
          destination_lng: parseFloat(form.destination_lng),
          population_affected: parseInt(form.population_affected, 10) || 0,
          priority: form.priority,
          notes: form.notes,
        },
      });
      setForm({
        ...form,
        destination_name: "",
        notes: "",
      });
      setMessage(`Request ${created.request_code} created with AI priority recommendation.`);
      await onRefresh();
    } catch (err) {
      setMessage(err.message);
    }
  };

  const handleApproveAndDispatch = async (id) => {
    setBusyId(id);
    setMessage("");
    try {
      await apiRequest(`/api/supply-requests/${id}/approve?dispatch_now=true`, {
        method: "POST",
      });
      setMessage("Human authorization granted — Dispatch & Monitoring Agents executed.");
      await onRefresh();
    } catch (err) {
      setMessage(err.message);
    } finally {
      setBusyId(null);
    }
  };

  const handleCancel = async (id) => {
    setBusyId(id);
    setMessage("");
    try {
      await apiRequest(`/api/supply-requests/${id}/cancel`, { method: "POST" });
      setMessage("Request cancelled and reserved inventory released.");
      await onRefresh();
    } catch (err) {
      setMessage(err.message);
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-white flex items-center gap-2">
          <Radio className="w-5 h-5 text-orange-400" /> Emergency Supply Requests
        </h1>
        <p className="text-xs text-slate-400">
          Manage relief supply requests, inspect AI priority recommendations, grant human authorization for dispatch, or safely cancel and release stock.
        </p>
      </div>

      {message && (
        <div className="cmd-card p-3 border-amber-500/40 text-xs text-amber-200">{message}</div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        <form onSubmit={handleCreate} className="cmd-card p-4 space-y-2.5">
          <h2 className="text-sm font-bold text-amber-300 flex items-center gap-1.5">
            <Plus className="w-4 h-4" /> Create Emergency Supply Request
          </h2>
          <select
            className="cmd-input"
            value={form.incident_id || incidents[0]?.id || ""}
            onChange={(e) => setForm({ ...form, incident_id: e.target.value })}
          >
            {incidents.map((inc) => (
              <option key={inc.id} value={inc.id}>
                {inc.incident_code} — {inc.location_name}
              </option>
            ))}
          </select>
          <input
            required
            className="cmd-input"
            placeholder="Destination Village / Camp"
            value={form.destination_name}
            onChange={(e) => setForm({ ...form, destination_name: e.target.value })}
          />
          <div className="grid grid-cols-2 gap-2">
            <input
              required
              type="number"
              step="0.0001"
              className="cmd-input"
              placeholder="Lat"
              value={form.destination_lat}
              onChange={(e) => setForm({ ...form, destination_lat: e.target.value })}
            />
            <input
              required
              type="number"
              step="0.0001"
              className="cmd-input"
              placeholder="Lng"
              value={form.destination_lng}
              onChange={(e) => setForm({ ...form, destination_lng: e.target.value })}
            />
          </div>
          <div className="grid grid-cols-2 gap-2">
            <input
              required
              type="number"
              min="1"
              className="cmd-input"
              placeholder="Population"
              value={form.population_affected}
              onChange={(e) => setForm({ ...form, population_affected: e.target.value })}
            />
            <select
              className="cmd-input"
              value={form.priority}
              onChange={(e) => setForm({ ...form, priority: e.target.value })}
            >
              {["Critical", "High", "Medium", "Low"].map((p) => (
                <option key={p}>{p}</option>
              ))}
            </select>
          </div>
          <textarea
            rows={2}
            className="cmd-input"
            placeholder="Notes..."
            value={form.notes}
            onChange={(e) => setForm({ ...form, notes: e.target.value })}
          />
          <button type="submit" className="cmd-btn-primary w-full">Submit Supply Request</button>
        </form>

        <div className="lg:col-span-2 cmd-card p-4 space-y-3">
          <div className="flex flex-wrap gap-2">
            <div className="relative flex-1 min-w-[200px]">
              <Search className="w-4 h-4 text-slate-500 absolute left-3 top-2.5" />
              <input
                className="cmd-input pl-9"
                placeholder="Search requests..."
                value={search}
                onChange={(e) => setSearch(e.target.value)}
              />
            </div>
            <select
              aria-label="Filter requests by status"
              className="cmd-input w-auto"
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
            >
              <option value="">All Statuses</option>
              {["Pending", "Analyzing", "Allocated", "Dispatched", "In Transit", "Delivered", "Cancelled"].map((s) => (
                <option key={s}>{s}</option>
              ))}
            </select>
            <select
              aria-label="Filter requests by priority"
              className="cmd-input w-auto"
              value={priorityFilter}
              onChange={(e) => setPriorityFilter(e.target.value)}
            >
              <option value="">All Priorities</option>
              {["Critical", "High", "Medium", "Low"].map((p) => (
                <option key={p}>{p}</option>
              ))}
            </select>
            <select
              aria-label="Sort requests"
              className="cmd-input w-auto"
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value)}
            >
              <option value="newest">Sort: Newest</option>
              <option value="priority">Sort: Priority</option>
              <option value="population">Sort: Population</option>
            </select>
          </div>

          <div className="space-y-2.5 max-h-[540px] overflow-y-auto pr-1">
            {filtered.map((req) => (
              <div
                key={req.id}
                className="p-3.5 rounded-xl bg-slate-900/75 border border-slate-800 space-y-2"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-xs font-mono text-amber-400">{req.request_code}</span>
                      <StatusBadge value={req.priority} />
                      <StatusBadge value={req.status} />
                      {req.ai_recommended_priority && (
                        <span className="text-[10px] px-2 py-0.5 rounded-full bg-purple-500/20 text-purple-300 border border-purple-500/40">
                          AI Rec: {req.ai_recommended_priority}
                        </span>
                      )}
                    </div>
                    <div className="text-sm font-bold text-white mt-1">
                      {req.destination_name} ({req.population_affected.toLocaleString()} people)
                    </div>
                  </div>
                  <div className="flex flex-wrap items-center gap-1.5">
                    {!["Delivered", "Cancelled"].includes(req.status) && (
                      <select
                        aria-label={`Change priority for ${req.request_code}`}
                        className="cmd-input !w-auto !py-1 text-xs"
                        value={req.priority}
                        onChange={(e) => handlePriorityChange(req.id, e.target.value)}
                      >
                        {["Critical", "High", "Medium", "Low"].map((p) => (
                          <option key={p}>{p}</option>
                        ))}
                      </select>
                    )}
                    {!["Delivered", "Cancelled", "Dispatched", "In Transit"].includes(req.status) && (
                      <button
                        type="button"
                        disabled={busyId === req.id}
                        onClick={() => handleApproveAndDispatch(req.id)}
                        className="cmd-btn-primary !px-3 !py-1 text-xs"
                      >
                        <CheckCircle2 className="w-3.5 h-3.5" />
                        {busyId === req.id ? "Dispatching..." : "Approve & Dispatch"}
                      </button>
                    )}
                    {!["Delivered", "Cancelled"].includes(req.status) && (
                      <button
                        type="button"
                        disabled={busyId === req.id}
                        onClick={() => handleCancel(req.id)}
                        className="cmd-btn-danger !px-2.5 !py-1 text-xs"
                      >
                        <XCircle className="w-3.5 h-3.5" /> Cancel
                      </button>
                    )}
                  </div>
                </div>
                <div className="flex flex-wrap gap-1.5 text-[11px]">
                  {Object.entries(req.required_supplies || {}).map(([cat, qty]) => (
                    <span
                      key={cat}
                      className="px-2 py-0.5 rounded bg-slate-800 text-slate-300 border border-slate-700"
                    >
                      {cat}: <strong className="text-white">{qty}</strong>
                    </span>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
