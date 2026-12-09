import React, { useState } from "react";
import { CloudRain, Eye, Image as ImageIcon, Plus, RefreshCw, Search, ShieldAlert, Wind } from "lucide-react";
import { apiRequest, resolveApiUrl } from "../api/client";
import StatusBadge from "../components/StatusBadge";

export default function DisasterMonitor({ incidents = [], onRefresh }) {
  const [search, setSearch] = useState("");
  const [severityFilter, setSeverityFilter] = useState("");
  const [selected, setSelected] = useState(null);
  const [creating, setCreating] = useState(false);
  const [analyzingId, setAnalyzingId] = useState(null);
  const [message, setMessage] = useState("");
  const [locForm, setLocForm] = useState({
    name: "",
    location_type: "Village",
    latitude: "16.80",
    longitude: "81.60",
    population_affected: "200",
    priority: "High",
    access_status: "Accessible",
  });
  const [form, setForm] = useState({
    title: "",
    disaster_type: "Flood",
    location_name: "",
    latitude: "16.82",
    longitude: "81.53",
    severity: "Critical",
    population_affected: "450",
    description: "",
    run_ai_pipeline: true,
  });

  const filtered = incidents.filter((inc) => {
    const matchesSearch =
      !search ||
      inc.title.toLowerCase().includes(search.toLowerCase()) ||
      inc.location_name.toLowerCase().includes(search.toLowerCase()) ||
      inc.incident_code.toLowerCase().includes(search.toLowerCase());
    const matchesSev = !severityFilter || inc.severity === severityFilter;
    return matchesSearch && matchesSev;
  });

  const openDetail = async (id) => {
    try {
      const detail = await apiRequest(`/api/incidents/${id}`);
      setSelected(detail);
    } catch (e) {
      setMessage(e.message);
    }
  };

  const handleCreate = async (e) => {
    e.preventDefault();
    setCreating(true);
    setMessage("");
    try {
      const created = await apiRequest("/api/incidents", {
        method: "POST",
        body: {
          title: form.title,
          disaster_type: form.disaster_type,
          location_name: form.location_name,
          latitude: parseFloat(form.latitude),
          longitude: parseFloat(form.longitude),
          severity: form.severity,
          population_affected: parseInt(form.population_affected, 10) || 0,
          description: form.description,
          is_simulated: true,
          run_ai_pipeline: form.run_ai_pipeline,
        },
      });
      setForm({
        title: "",
        disaster_type: "Flood",
        location_name: "",
        latitude: "16.82",
        longitude: "81.53",
        severity: "Critical",
        population_affected: "450",
        description: "",
        run_ai_pipeline: true,
      });
      setMessage(`Incident ${created.incident_code} created and analyzed.`);
      await onRefresh();
      await openDetail(created.id);
    } catch (err) {
      setMessage(err.message);
    } finally {
      setCreating(false);
    }
  };

  const handleStatusChange = async (id, status) => {
    try {
      await apiRequest(`/api/incidents/${id}`, { method: "PUT", body: { status } });
      await onRefresh();
      if (selected?.id === id) await openDetail(id);
    } catch (err) {
      setMessage(err.message);
    }
  };

  const handleSeverityChange = async (id, severity) => {
    try {
      await apiRequest(`/api/incidents/${id}`, { method: "PUT", body: { severity } });
      await onRefresh();
      if (selected?.id === id) await openDetail(id);
    } catch (err) {
      setMessage(err.message);
    }
  };

  const handleAddLocation = async (e) => {
    e.preventDefault();
    if (!selected) return;
    try {
      await apiRequest(`/api/incidents/${selected.id}/locations`, {
        method: "POST",
        body: {
          ...locForm,
          latitude: parseFloat(locForm.latitude),
          longitude: parseFloat(locForm.longitude),
          population_affected: parseInt(locForm.population_affected, 10) || 0,
        },
      });
      setLocForm({
        name: "",
        location_type: "Village",
        latitude: "16.80",
        longitude: "81.60",
        population_affected: "200",
        priority: "High",
        access_status: "Accessible",
      });
      setMessage("Affected location added and incident population updated.");
      await onRefresh();
      await openDetail(selected.id);
    } catch (err) {
      setMessage(err.message);
    }
  };

  const handleUpdateLocation = async (locId, patch) => {
    if (!selected) return;
    try {
      await apiRequest(`/api/incidents/${selected.id}/locations/${locId}`, {
        method: "PUT",
        body: patch,
      });
      await onRefresh();
      await openDetail(selected.id);
    } catch (err) {
      setMessage(err.message);
    }
  };

  const handleUploadImage = async (id, file) => {
    if (!file) return;
    const fd = new FormData();
    fd.append("file", file);
    try {
      await apiRequest(`/api/incidents/${id}/image`, { method: "POST", body: fd });
      setMessage("Disaster image uploaded.");
      await onRefresh();
      await openDetail(id);
    } catch (err) {
      setMessage(err.message);
    }
  };

  const handleRunAI = async (id) => {
    setAnalyzingId(id);
    try {
      await apiRequest("/api/emergency/analyze", {
        method: "POST",
        body: { incident_id: id },
      });
      setMessage("8-Agent LangGraph analysis completed and staged for coordinator review.");
      await onRefresh();
      await openDetail(id);
    } catch (err) {
      setMessage(err.message);
    } finally {
      setAnalyzingId(null);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-white flex items-center gap-2">
            <ShieldAlert className="w-5 h-5 text-red-400" /> Disaster Monitoring &amp; Incident Management
          </h1>
          <p className="text-xs text-slate-400">
            Create disaster incidents, inspect weather telemetry (live Open-Meteo or clearly-labelled simulated fallback), upload imagery, and trigger AI swarm analysis.
          </p>
        </div>
      </div>

      {message && (
        <div className="cmd-card p-3 border-amber-500/40 text-xs text-amber-200">{message}</div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        {/* Create Incident Form */}
        <form onSubmit={handleCreate} className="cmd-card p-4 space-y-3">
          <h2 className="text-sm font-bold text-amber-300 flex items-center gap-1.5">
            <Plus className="w-4 h-4" /> Report / Simulate Disaster Incident
          </h2>
          <div>
            <label className="text-xs text-slate-400">Incident Title</label>
            <input
              required
              className="cmd-input mt-1"
              placeholder="e.g., Godavari Flash Flood Alert"
              value={form.title}
              onChange={(e) => setForm({ ...form, title: e.target.value })}
            />
          </div>
          <div className="grid grid-cols-2 gap-2.5">
            <div>
              <label className="text-xs text-slate-400">Disaster Type</label>
              <select
                className="cmd-input mt-1"
                value={form.disaster_type}
                onChange={(e) => setForm({ ...form, disaster_type: e.target.value })}
              >
                {["Flood", "Cyclone", "Earthquake", "Landslide", "Heavy Rainfall", "Other"].map((t) => (
                  <option key={t}>{t}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="text-xs text-slate-400">Severity</label>
              <select
                className="cmd-input mt-1"
                value={form.severity}
                onChange={(e) => setForm({ ...form, severity: e.target.value })}
              >
                {["Critical", "High", "Medium", "Low"].map((s) => (
                  <option key={s}>{s}</option>
                ))}
              </select>
            </div>
          </div>
          <div>
            <label className="text-xs text-slate-400">Affected Location</label>
            <input
              required
              className="cmd-input mt-1"
              placeholder="Village / District"
              value={form.location_name}
              onChange={(e) => setForm({ ...form, location_name: e.target.value })}
            />
          </div>
          <div className="grid grid-cols-3 gap-2">
            <div>
              <label className="text-xs text-slate-400">Latitude</label>
              <input
                type="number"
                step="0.0001"
                required
                className="cmd-input mt-1"
                value={form.latitude}
                onChange={(e) => setForm({ ...form, latitude: e.target.value })}
              />
            </div>
            <div>
              <label className="text-xs text-slate-400">Longitude</label>
              <input
                type="number"
                step="0.0001"
                required
                className="cmd-input mt-1"
                value={form.longitude}
                onChange={(e) => setForm({ ...form, longitude: e.target.value })}
              />
            </div>
            <div>
              <label className="text-xs text-slate-400">Population</label>
              <input
                type="number"
                min="0"
                required
                className="cmd-input mt-1"
                value={form.population_affected}
                onChange={(e) => setForm({ ...form, population_affected: e.target.value })}
              />
            </div>
          </div>
          <div>
            <label className="text-xs text-slate-400">Field Notes</label>
            <textarea
              rows={2}
              className="cmd-input mt-1"
              placeholder="Access conditions, water level, rescue urgency..."
              value={form.description}
              onChange={(e) => setForm({ ...form, description: e.target.value })}
            />
          </div>
          <label className="flex items-center gap-2 text-xs text-slate-300 cursor-pointer">
            <input
              type="checkbox"
              checked={form.run_ai_pipeline}
              onChange={(e) => setForm({ ...form, run_ai_pipeline: e.target.checked })}
            />
            Run 8-Agent LangGraph Swarm immediately
          </label>
          <button type="submit" disabled={creating} className="cmd-btn-primary w-full">
            {creating ? "Creating & Analyzing..." : "Create Disaster Incident"}
          </button>
        </form>

        {/* Incidents List */}
        <div className="lg:col-span-2 cmd-card p-4 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="relative flex-1 min-w-[200px]">
              <Search className="w-4 h-4 text-slate-500 absolute left-3 top-2.5" />
              <input
                className="cmd-input pl-9"
                placeholder="Search incidents by code, title, location..."
                value={search}
                onChange={(e) => setSearch(e.target.value)}
              />
            </div>
            <select
              className="cmd-input w-auto"
              value={severityFilter}
              onChange={(e) => setSeverityFilter(e.target.value)}
            >
              <option value="">All Severities</option>
              {["Critical", "High", "Medium", "Low"].map((s) => (
                <option key={s}>{s}</option>
              ))}
            </select>
          </div>

          <div className="space-y-2.5 max-h-[540px] overflow-y-auto pr-1">
            {filtered.map((inc) => {
              const w = inc.weather_snapshot || {};
              return (
                <div
                  key={inc.id}
                  className="p-3.5 rounded-xl bg-slate-900/75 border border-slate-800 hover:border-amber-500/50 transition-all"
                >
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="text-xs font-mono text-amber-400">{inc.incident_code}</span>
                        <StatusBadge value={inc.severity} />
                        <StatusBadge value={inc.status} />
                        {inc.is_simulated && (
                          <span className="text-[10px] px-2 py-0.5 rounded bg-slate-800 text-amber-300 border border-amber-500/30">
                            SIMULATED
                          </span>
                        )}
                      </div>
                      <h3 className="text-sm font-bold text-white mt-1">{inc.title}</h3>
                      <p className="text-xs text-slate-400">
                        {inc.disaster_type} • {inc.location_name} • {inc.population_affected.toLocaleString()} affected •{" "}
                        {inc.affected_locations?.length || 1} zone(s)
                      </p>
                    </div>
                    <div className="flex flex-wrap gap-1.5">
                      <button
                        type="button"
                        onClick={() => openDetail(inc.id)}
                        className="cmd-btn-secondary !px-2.5 !py-1 text-xs"
                      >
                        <Eye className="w-3.5 h-3.5" /> Details
                      </button>
                      <button
                        type="button"
                        disabled={analyzingId === inc.id}
                        onClick={() => handleRunAI(inc.id)}
                        className="cmd-btn-primary !px-2.5 !py-1 text-xs"
                      >
                        {analyzingId === inc.id ? "Running..." : "Run AI Swarm"}
                      </button>
                    </div>
                  </div>
                  {/* Weather strip */}
                  <div className="mt-2.5 pt-2 border-t border-slate-800/80 flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-300">
                    <div className="flex flex-wrap items-center gap-3">
                      <span>Temp: {w.temperature_c ?? "—"}°C</span>
                      <span className="inline-flex items-center gap-1">
                        <CloudRain className="w-3.5 h-3.5 text-blue-400" /> {w.rainfall_mm ?? "—"} mm/h
                      </span>
                      <span className="inline-flex items-center gap-1">
                        <Wind className="w-3.5 h-3.5 text-cyan-400" /> {w.wind_speed_kmh ?? "—"} km/h
                      </span>
                      <span>{w.condition || "Unknown"}</span>
                    </div>
                    <span className={w.is_simulated ? "text-amber-400" : "text-emerald-400"}>
                      {w.is_simulated ? "Simulated Weather" : "Live Open-Meteo"}
                    </span>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </div>

      {/* Incident Detail Drawer/Panel */}
      {selected && (
        <div className="cmd-card p-5 border-amber-500/40 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 pb-3">
            <div>
              <span className="text-xs font-mono text-amber-400">{selected.incident_code}</span>
              <h2 className="text-lg font-bold text-white">{selected.title}</h2>
              <div className="text-xs text-slate-400">
                Coordinates: {selected.latitude}, {selected.longitude} • Population:{" "}
                {selected.population_affected.toLocaleString()}
              </div>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <select
                aria-label="Update incident severity"
                className="cmd-input w-auto text-xs"
                value={selected.severity}
                onChange={(e) => handleSeverityChange(selected.id, e.target.value)}
              >
                {["Critical", "High", "Medium", "Low"].map((s) => (
                  <option key={s}>{s}</option>
                ))}
              </select>
              <select
                aria-label="Update incident status"
                className="cmd-input w-auto text-xs"
                value={selected.status}
                onChange={(e) => handleStatusChange(selected.id, e.target.value)}
              >
                {["Active", "Responding", "Contained", "Resolved"].map((s) => (
                  <option key={s}>{s}</option>
                ))}
              </select>
              <label className="cmd-btn-secondary !py-1.5 text-xs cursor-pointer">
                <ImageIcon className="w-3.5 h-3.5" /> Upload Photo
                <input
                  type="file"
                  accept="image/*"
                  className="hidden"
                  onChange={(e) => handleUploadImage(selected.id, e.target.files?.[0])}
                />
              </label>
              <button
                type="button"
                onClick={async () => {
                  await apiRequest(`/api/incidents/${selected.id}/refresh-weather`, { method: "POST" });
                  await openDetail(selected.id);
                }}
                className="cmd-btn-secondary !py-1.5 text-xs"
              >
                <RefreshCw className="w-3.5 h-3.5" /> Refresh Weather
              </button>
              <button
                type="button"
                onClick={async () => {
                  try {
                    await apiRequest(`/api/incidents/${selected.id}/close`, { method: "POST" });
                    setMessage(`Incident ${selected.incident_code} closed (Resolved).`);
                    await onRefresh();
                    await openDetail(selected.id);
                  } catch (err) {
                    setMessage(err.message);
                  }
                }}
                className="cmd-btn-secondary !py-1.5 text-xs text-emerald-300 border-emerald-500/40"
              >
                Close Incident
              </button>
              <button
                type="button"
                onClick={async () => {
                  try {
                    await apiRequest(`/api/incidents/${selected.id}`, { method: "DELETE" });
                    setMessage(`Incident ${selected.incident_code} deleted.`);
                    setSelected(null);
                    await onRefresh();
                  } catch (err) {
                    setMessage(err.message);
                  }
                }}
                className="cmd-btn-danger !py-1.5 text-xs"
              >
                Delete
              </button>
              <button
                type="button"
                onClick={() => setSelected(null)}
                className="cmd-btn-secondary !py-1.5 text-xs"
              >
                Close Panel
              </button>
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
            <div className="p-3 rounded-xl bg-slate-900/70 border border-slate-800 space-y-1.5">
              <div className="font-bold text-amber-300">Weather &amp; Advisories</div>
              <div className="text-slate-300">{selected.weather_snapshot?.label}</div>
              {(selected.weather_snapshot?.alerts || []).map((a, idx) => (
                <div key={idx} className="text-slate-400">{a}</div>
              ))}
              {selected.image_url && (
                <img
                  src={resolveApiUrl(selected.image_url)}
                  alt="Disaster scene"
                  className="mt-2 rounded-lg max-h-36 w-full object-cover border border-slate-700"
                />
              )}
            </div>

            <div className="p-3 rounded-xl bg-slate-900/70 border border-slate-800 space-y-1.5">
              <div className="font-bold text-purple-300">AI Swarm Analysis &amp; Requirements</div>
              <pre className="text-[11px] text-slate-300 whitespace-pre-wrap max-h-40 overflow-y-auto">
                {JSON.stringify(selected.ai_analysis || {}, null, 2)}
              </pre>
            </div>

            <div className="p-3 rounded-xl bg-slate-900/70 border border-slate-800 space-y-1.5">
              <div className="font-bold text-blue-300">
                Assigned Deliveries ({selected.delivery_orders?.length || 0})
              </div>
              {(selected.delivery_orders || []).map((d) => (
                <div key={d.id} className="flex items-center justify-between py-1 border-b border-slate-800">
                  <span>
                    {d.order_code} → {d.destination} ({d.vehicle_code || "Unassigned"})
                  </span>
                  <StatusBadge value={d.status} />
                </div>
              ))}
              {!selected.delivery_orders?.length && (
                <div className="text-slate-400">No delivery orders generated yet.</div>
              )}
            </div>
          </div>

          {/* Affected Locations & Population Management */}
          <div className="pt-3 border-t border-slate-800 space-y-3 text-xs">
            <div className="font-bold text-amber-300">
              Affected Locations &amp; Population Management ({selected.affected_locations?.length || 0})
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-2.5">
              {(selected.affected_locations || []).map((loc) => (
                <div key={loc.id} className="p-2.5 rounded-xl bg-slate-900 border border-slate-800 space-y-1.5">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-bold text-white">{loc.name}</span>
                    <StatusBadge value={loc.priority} />
                  </div>
                  <div className="text-slate-300">
                    {loc.location_type} • Pop: <strong>{loc.population_affected}</strong>
                  </div>
                  <div className="grid grid-cols-2 gap-1.5">
                    <select
                      aria-label={`Priority for ${loc.name}`}
                      className="cmd-input !py-1 text-[11px]"
                      value={loc.priority}
                      onChange={(e) => handleUpdateLocation(loc.id, { priority: e.target.value })}
                    >
                      {["Critical", "High", "Medium", "Low"].map((p) => (
                        <option key={p}>{p}</option>
                      ))}
                    </select>
                    <select
                      aria-label={`Access status for ${loc.name}`}
                      className="cmd-input !py-1 text-[11px]"
                      value={loc.access_status}
                      onChange={(e) => handleUpdateLocation(loc.id, { access_status: e.target.value })}
                    >
                      {["Accessible", "Partially Blocked", "Cut Off"].map((a) => (
                        <option key={a}>{a}</option>
                      ))}
                    </select>
                  </div>
                </div>
              ))}
            </div>
            <form onSubmit={handleAddLocation} className="grid grid-cols-2 md:grid-cols-7 gap-2 items-end bg-slate-900/60 p-3 rounded-xl border border-slate-800">
              <div className="col-span-2">
                <label htmlFor="loc-name" className="text-[11px] text-slate-300">Add Affected Zone</label>
                <input
                  id="loc-name"
                  required
                  className="cmd-input mt-0.5"
                  placeholder="Village / Ward Name"
                  value={locForm.name}
                  onChange={(e) => setLocForm({ ...locForm, name: e.target.value })}
                />
              </div>
              <div>
                <label htmlFor="loc-pop" className="text-[11px] text-slate-300">Population</label>
                <input
                  id="loc-pop"
                  type="number"
                  min="1"
                  required
                  className="cmd-input mt-0.5"
                  value={locForm.population_affected}
                  onChange={(e) => setLocForm({ ...locForm, population_affected: e.target.value })}
                />
              </div>
              <div>
                <label htmlFor="loc-lat" className="text-[11px] text-slate-300">Lat</label>
                <input
                  id="loc-lat"
                  type="number"
                  step="0.0001"
                  className="cmd-input mt-0.5"
                  value={locForm.latitude}
                  onChange={(e) => setLocForm({ ...locForm, latitude: e.target.value })}
                />
              </div>
              <div>
                <label htmlFor="loc-lng" className="text-[11px] text-slate-300">Lng</label>
                <input
                  id="loc-lng"
                  type="number"
                  step="0.0001"
                  className="cmd-input mt-0.5"
                  value={locForm.longitude}
                  onChange={(e) => setLocForm({ ...locForm, longitude: e.target.value })}
                />
              </div>
              <div>
                <label htmlFor="loc-prio" className="text-[11px] text-slate-300">Priority</label>
                <select
                  id="loc-prio"
                  className="cmd-input mt-0.5"
                  value={locForm.priority}
                  onChange={(e) => setLocForm({ ...locForm, priority: e.target.value })}
                >
                  {["Critical", "High", "Medium", "Low"].map((p) => (
                    <option key={p}>{p}</option>
                  ))}
                </select>
              </div>
              <button type="submit" className="cmd-btn-primary !py-2 text-xs">Add Zone</button>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
