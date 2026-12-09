import React, { useState } from "react";
import { CheckCircle2, Eye, PackageCheck, Play } from "lucide-react";
import { apiRequest } from "../api/client";
import DisasterMapView from "../components/DisasterMapView";
import StatusBadge from "../components/StatusBadge";

export default function DeliveriesPage({
  deliveries = [],
  warehouses = [],
  vehicles = [],
  roadConditions = [],
  onRefresh,
}) {
  const [selectedDetail, setSelectedDetail] = useState(null);
  const [busyId, setBusyId] = useState(null);
  const [assignVehicleId, setAssignVehicleId] = useState("");
  const [message, setMessage] = useState("");

  const availableVehicles = vehicles.filter(
    (v) => v.availability_status === "Available" && v.operational_status === "Operational"
  );

  const handleAssignVehicle = async (deliveryId) => {
    if (!assignVehicleId) return;
    setBusyId(deliveryId);
    setMessage("");
    try {
      await apiRequest(`/api/deliveries/${deliveryId}/assign-vehicle`, {
        method: "POST",
        body: { vehicle_id: parseInt(assignVehicleId, 10) },
      });
      setAssignVehicleId("");
      setMessage("Vehicle assigned after capacity & availability validation.");
      await onRefresh();
      await openDetail(deliveryId);
    } catch (err) {
      setMessage(err.message);
    } finally {
      setBusyId(null);
    }
  };

  const openDetail = async (id) => {
    try {
      const detail = await apiRequest(`/api/deliveries/${id}`);
      setSelectedDetail(detail);
    } catch (err) {
      setMessage(err.message);
    }
  };

  const handleAdvance = async (id, markDelivered = false) => {
    setBusyId(id);
    setMessage("");
    try {
      await apiRequest(`/api/deliveries/${id}/advance?mark_delivered=${markDelivered}`, {
        method: "POST",
      });
      await onRefresh();
      await openDetail(id);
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
          <PackageCheck className="w-5 h-5 text-emerald-400" /> Relief Delivery Management
        </h1>
        <p className="text-xs text-slate-400">
          Track active and completed relief orders, inspect route geometry and simulated GPS checkpoints, and verify delivery completion.
        </p>
      </div>

      {message && (
        <div className="cmd-card p-3 border-amber-500/40 text-xs text-amber-200">{message}</div>
      )}

      <DisasterMapView
        warehouses={warehouses}
        vehicles={vehicles}
        deliveries={deliveries}
        roadConditions={roadConditions}
        highlightedDeliveryId={selectedDetail?.id || null}
        onSelectDelivery={(d) => openDetail(d.id)}
        heightClass="h-[340px]"
      />

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        <div className="lg:col-span-2 cmd-card p-4 space-y-2.5">
          <h2 className="text-sm font-bold text-white">Delivery Orders ({deliveries.length})</h2>
          {deliveries.map((d) => (
            <div
              key={d.id}
              className={`p-3.5 rounded-xl border transition-all ${
                selectedDetail?.id === d.id
                  ? "bg-slate-900 border-amber-400"
                  : "bg-slate-900/70 border-slate-800"
              }`}
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="text-xs font-mono text-amber-400">{d.order_code}</span>
                    <StatusBadge value={d.status} />
                    <StatusBadge value={d.priority} />
                  </div>
                  <div className="text-sm font-bold text-white mt-1">
                    {d.warehouse_name} → {d.destination_name}
                  </div>
                  <div className="text-xs text-slate-400">
                    Vehicle: {d.vehicle?.vehicle_code || "Pending"} ({d.vehicle?.vehicle_type || "—"}) •{" "}
                    {d.distance_km} km • ETA {d.estimated_duration_min} min
                  </div>
                </div>
                <div className="flex flex-wrap gap-1.5">
                  <button
                    type="button"
                    onClick={() => openDetail(d.id)}
                    className="cmd-btn-secondary !px-2.5 !py-1 text-xs"
                  >
                    <Eye className="w-3.5 h-3.5" /> Inspect
                  </button>
                  {["Dispatched", "In Transit", "Rerouted"].includes(d.status) && (
                    <>
                      <button
                        type="button"
                        disabled={busyId === d.id}
                        onClick={() => handleAdvance(d.id, false)}
                        className="cmd-btn-secondary !px-2.5 !py-1 text-xs"
                      >
                        <Play className="w-3.5 h-3.5" /> Step
                      </button>
                      <button
                        type="button"
                        disabled={busyId === d.id}
                        onClick={() => handleAdvance(d.id, true)}
                        className="cmd-btn-primary !px-2.5 !py-1 text-xs"
                      >
                        <CheckCircle2 className="w-3.5 h-3.5" /> Complete
                      </button>
                    </>
                  )}
                </div>
              </div>
              <div className="mt-2.5 w-full bg-slate-800 h-2 rounded-full overflow-hidden">
                <div
                  className="bg-gradient-to-r from-amber-500 to-emerald-400 h-full transition-all"
                  style={{ width: `${d.progress_pct}%` }}
                />
              </div>
            </div>
          ))}
        </div>

        <div className="cmd-card p-4 space-y-3">
          <h2 className="text-sm font-bold text-amber-300">Delivery Telemetry &amp; Tracking</h2>
          {!selectedDetail ? (
            <div className="text-xs text-slate-400">
              Click any delivery order or map route polyline to inspect route geometry, cargo manifest, and tracking breadcrumbs.
            </div>
          ) : (
            <div className="space-y-3 text-xs">
              <div>
                <div className="font-bold text-white text-sm">{selectedDetail.order_code}</div>
                <div className="text-slate-400">{selectedDetail.route_safety_note}</div>
              </div>
              <div className="p-2.5 rounded-xl bg-slate-900 border border-slate-800">
                <div className="font-semibold text-blue-300 mb-1">Cargo Manifest</div>
                {Object.entries(selectedDetail.cargo_summary || {}).map(([k, v]) => (
                  <div key={k} className="flex justify-between text-slate-300">
                    <span>{k}</span>
                    <span className="font-bold text-white">{v}</span>
                  </div>
                ))}
              </div>
              {!["Delivered", "Cancelled"].includes(selectedDetail.status) && (
                <div className="p-2.5 rounded-xl bg-slate-900 border border-slate-800 space-y-2">
                  <label htmlFor="manual-veh-select" className="font-semibold text-amber-300 block">
                    Assign / Reassign Vehicle (Capacity Checked)
                  </label>
                  <div className="flex gap-1.5">
                    <select
                      id="manual-veh-select"
                      className="cmd-input !py-1 text-xs"
                      value={assignVehicleId}
                      onChange={(e) => setAssignVehicleId(e.target.value)}
                    >
                      <option value="">Choose available vehicle...</option>
                      {availableVehicles.map((v) => (
                        <option key={v.id} value={v.id}>
                          {v.vehicle_code} ({v.vehicle_type}, {v.load_capacity_kg} kg)
                        </option>
                      ))}
                    </select>
                    <button
                      type="button"
                      disabled={!assignVehicleId || busyId === selectedDetail.id}
                      onClick={() => handleAssignVehicle(selectedDetail.id)}
                      className="cmd-btn-primary !px-2.5 !py-1 text-xs shrink-0"
                    >
                      Assign
                    </button>
                  </div>
                </div>
              )}
              <div className="space-y-1.5 max-h-64 overflow-y-auto">
                <div className="font-semibold text-purple-300">Tracking History</div>
                {(selectedDetail.tracking_history || []).map((t) => (
                  <div key={t.id} className="p-2 rounded-lg bg-slate-900/70 border border-slate-800">
                    <div className="flex justify-between">
                      <span className="font-semibold text-amber-300">{t.status}</span>
                      <span className="text-slate-500">
                        {t.recorded_at ? new Date(t.recorded_at).toLocaleTimeString() : ""}
                      </span>
                    </div>
                    <div className="text-slate-300">{t.event_note}</div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
