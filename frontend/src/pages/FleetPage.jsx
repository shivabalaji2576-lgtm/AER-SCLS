import React, { useState } from "react";
import { AlertOctagon, Navigation, Plus, Search, Truck } from "lucide-react";
import { apiRequest } from "../api/client";
import DisasterMapView from "../components/DisasterMapView";
import StatusBadge from "../components/StatusBadge";

export default function FleetPage({ vehicles = [], warehouses = [], deliveries = [], onRefresh }) {
  const [search, setSearch] = useState("");
  const [typeFilter, setTypeFilter] = useState("");
  const [message, setMessage] = useState("");
  const [ticking, setTicking] = useState(false);
  const [form, setForm] = useState({
    registration_number: "",
    vehicle_type: "Heavy Truck",
    load_capacity_kg: "10000",
    current_location_name: "Vijayawada Central Relief Hub",
    latitude: "16.5062",
    longitude: "80.6480",
    driver_name: "",
    driver_phone: "",
  });

  const filtered = vehicles.filter((v) => {
    const matchSearch =
      !search ||
      v.vehicle_code.toLowerCase().includes(search.toLowerCase()) ||
      v.registration_number.toLowerCase().includes(search.toLowerCase()) ||
      (v.driver?.name || "").toLowerCase().includes(search.toLowerCase());
    const matchType = !typeFilter || v.vehicle_type === typeFilter;
    return matchSearch && matchType;
  });

  const handleRegister = async (e) => {
    e.preventDefault();
    setMessage("");
    try {
      await apiRequest("/api/vehicles", {
        method: "POST",
        body: {
          ...form,
          load_capacity_kg: parseInt(form.load_capacity_kg, 10),
          latitude: parseFloat(form.latitude),
          longitude: parseFloat(form.longitude),
        },
      });
      setForm({
        registration_number: "",
        vehicle_type: "Heavy Truck",
        load_capacity_kg: "10000",
        current_location_name: "Vijayawada Central Relief Hub",
        latitude: "16.5062",
        longitude: "80.6480",
        driver_name: "",
        driver_phone: "",
      });
      setMessage("Vehicle & driver registered.");
      await onRefresh();
    } catch (e) {
      setMessage(e.message);
    }
  };

  const handleStatusChange = async (id, availability_status) => {
    try {
      await apiRequest(`/api/vehicles/${id}`, {
        method: "PUT",
        body: { availability_status },
      });
      await onRefresh();
    } catch (e) {
      setMessage(e.message);
    }
  };

  const handleBreakdown = async (id) => {
    setMessage("");
    try {
      const res = await apiRequest(`/api/vehicles/${id}/breakdown`, { method: "POST" });
      setMessage(
        res.replan
          ? `Breakdown recorded; Fleet & Monitoring Agents reassigned active order (${res.replan.explanation}).`
          : "Vehicle marked Breakdown / Unavailable."
      );
      await onRefresh();
    } catch (e) {
      setMessage(e.message);
    }
  };

  const handleRestore = async (id) => {
    setMessage("");
    try {
      const res = await apiRequest(`/api/vehicles/${id}/restore`, { method: "POST" });
      setMessage(`Vehicle ${res.vehicle_code} restored to Operational / Available standby.`);
      await onRefresh();
    } catch (e) {
      setMessage(e.message);
    }
  };

  const handleMovementTick = async () => {
    setTicking(true);
    try {
      const res = await apiRequest("/api/vehicles/tick-movement", { method: "POST" });
      setMessage(`Simulated GPS movement tick applied to ${res.updated_count} active vehicle(s).`);
      await onRefresh();
    } catch (e) {
      setMessage(e.message);
    } finally {
      setTicking(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-white flex items-center gap-2">
            <Truck className="w-5 h-5 text-amber-400" /> Emergency Fleet Management
          </h1>
          <p className="text-xs text-slate-400">
            Track emergency vehicles (simulated GPS telemetry), enforce capacity validation, register new units, and trigger automatic breakdown reassignment.
          </p>
        </div>
        <button
          type="button"
          onClick={handleMovementTick}
          disabled={ticking}
          className="cmd-btn-primary"
        >
          <Navigation className="w-4 h-4" />
          {ticking ? "Updating Telemetry..." : "Simulate GPS Movement Step"}
        </button>
      </div>

      {message && (
        <div className="cmd-card p-3 border-amber-500/40 text-xs text-amber-200">{message}</div>
      )}

      <DisasterMapView
        warehouses={warehouses}
        vehicles={vehicles}
        deliveries={deliveries}
        heightClass="h-[340px]"
      />

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        <div className="lg:col-span-2 cmd-card p-4 space-y-3">
          <div className="flex flex-wrap items-center gap-2">
            <div className="relative flex-1 min-w-[200px]">
              <Search className="w-4 h-4 text-slate-500 absolute left-3 top-2.5" />
              <input
                className="cmd-input pl-9"
                placeholder="Search vehicle code, registration, driver..."
                value={search}
                onChange={(e) => setSearch(e.target.value)}
              />
            </div>
            <select
              className="cmd-input w-auto"
              value={typeFilter}
              onChange={(e) => setTypeFilter(e.target.value)}
            >
              <option value="">All Vehicle Types</option>
              {["Heavy Truck", "Mini Truck", "Van", "Ambulance", "Rescue Vehicle"].map((t) => (
                <option key={t}>{t}</option>
              ))}
            </select>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="text-slate-400 border-b border-slate-800">
                <tr>
                  <th className="py-2">Vehicle</th>
                  <th className="py-2">Type &amp; Capacity</th>
                  <th className="py-2">Driver</th>
                  <th className="py-2">Availability</th>
                  <th className="py-2">Assignment</th>
                  <th className="py-2 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {filtered.map((v) => (
                  <tr key={v.id}>
                    <td className="py-2.5">
                      <div className="font-bold text-white">{v.vehicle_code}</div>
                      <div className="text-[11px] text-slate-400">{v.registration_number}</div>
                    </td>
                    <td className="py-2.5">
                      <div>{v.vehicle_type}</div>
                      <div className="text-[11px] text-amber-300">{v.load_capacity_kg.toLocaleString()} kg</div>
                    </td>
                    <td className="py-2.5">
                      <div>{v.driver?.name || "Unassigned"}</div>
                      <div className="text-[11px] text-slate-400">{v.driver?.phone || ""}</div>
                    </td>
                    <td className="py-2.5 space-y-1">
                      <div><StatusBadge value={v.availability_status} /></div>
                      {v.operational_status !== "Operational" && (
                        <div><StatusBadge value={v.operational_status} /></div>
                      )}
                      <div className="text-[10px] text-slate-400">Fuel: {v.fuel_pct ?? 90}%</div>
                    </td>
                    <td className="py-2.5 text-slate-300">{v.current_assignment || "Standby"}</td>
                    <td className="py-2.5 text-right space-x-1.5">
                      <select
                        aria-label={`Availability status for ${v.vehicle_code}`}
                        className="cmd-input !w-auto !py-1 text-[11px] inline-block"
                        value={v.availability_status}
                        onChange={(e) => handleStatusChange(v.id, e.target.value)}
                      >
                        {["Available", "Assigned", "In Transit", "Maintenance", "Unavailable"].map((s) => (
                          <option key={s}>{s}</option>
                        ))}
                      </select>
                      {v.operational_status === "Breakdown" ? (
                        <button
                          type="button"
                          onClick={() => handleRestore(v.id)}
                          className="cmd-btn-secondary !px-2 !py-1 text-[11px] text-emerald-300 border-emerald-500/40"
                          title="Repair and return vehicle to operational fleet"
                        >
                          Restore
                        </button>
                      ) : (
                        <button
                          type="button"
                          onClick={() => handleBreakdown(v.id)}
                          className="cmd-btn-danger !px-2 !py-1 text-[11px]"
                          title="Simulate or report vehicle breakdown"
                        >
                          <AlertOctagon className="w-3 h-3" /> Breakdown
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        {/* Register Vehicle */}
        <form onSubmit={handleRegister} className="cmd-card p-4 space-y-2.5">
          <h2 className="text-sm font-bold text-amber-300 flex items-center gap-1.5">
            <Plus className="w-4 h-4" /> Register Emergency Vehicle
          </h2>
          <input
            required
            className="cmd-input"
            placeholder="Registration Number (e.g., AP-16-TR-9001)"
            value={form.registration_number}
            onChange={(e) => setForm({ ...form, registration_number: e.target.value })}
          />
          <div className="grid grid-cols-2 gap-2">
            <select
              className="cmd-input"
              value={form.vehicle_type}
              onChange={(e) => setForm({ ...form, vehicle_type: e.target.value })}
            >
              {["Heavy Truck", "Mini Truck", "Van", "Ambulance", "Rescue Vehicle"].map((t) => (
                <option key={t}>{t}</option>
              ))}
            </select>
            <input
              required
              type="number"
              className="cmd-input"
              placeholder="Capacity (kg)"
              value={form.load_capacity_kg}
              onChange={(e) => setForm({ ...form, load_capacity_kg: e.target.value })}
            />
          </div>
          <input
            required
            className="cmd-input"
            placeholder="Base / Current Location"
            value={form.current_location_name}
            onChange={(e) => setForm({ ...form, current_location_name: e.target.value })}
          />
          <div className="grid grid-cols-2 gap-2">
            <input
              required
              className="cmd-input"
              placeholder="Driver Name"
              value={form.driver_name}
              onChange={(e) => setForm({ ...form, driver_name: e.target.value })}
            />
            <input
              required
              className="cmd-input"
              placeholder="Driver Phone"
              value={form.driver_phone}
              onChange={(e) => setForm({ ...form, driver_phone: e.target.value })}
            />
          </div>
          <button type="submit" className="cmd-btn-primary w-full">Register Vehicle</button>
        </form>
      </div>
    </div>
  );
}
