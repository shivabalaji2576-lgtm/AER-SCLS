import React, { useState } from "react";
import { AlertTriangle, CheckCircle, Route as RouteIcon } from "lucide-react";
import { apiRequest } from "../api/client";
import DisasterMapView from "../components/DisasterMapView";
import StatusBadge from "../components/StatusBadge";

export default function RoutePlannerPage({
  incidents = [],
  warehouses = [],
  vehicles = [],
  deliveries = [],
  roadConditions = [],
  onRefresh,
}) {
  const [warehouseId, setWarehouseId] = useState(warehouses[0]?.id || 1);
  const [destLat, setDestLat] = useState("16.8220");
  const [destLng, setDestLng] = useState("81.5310");
  const [destName, setDestName] = useState("Village A (Godavari Bank)");
  const [calcResult, setCalcResult] = useState(null);
  const [highlightedDeliveryId, setHighlightedDeliveryId] = useState(null);
  const [busyId, setBusyId] = useState(null);
  const [message, setMessage] = useState("");

  const handleCalculate = async (e) => {
    e.preventDefault();
    setMessage("");
    try {
      const res = await apiRequest("/api/routes/calculate", {
        method: "POST",
        body: {
          warehouse_id: parseInt(warehouseId, 10),
          destination_lat: parseFloat(destLat),
          destination_lng: parseFloat(destLng),
          destination_name: destName,
        },
      });
      setCalcResult(res);
    } catch (err) {
      setMessage(err.message);
    }
  };

  const handleToggleBlock = async (seg) => {
    setBusyId(seg.id);
    setMessage("");
    try {
      const res = await apiRequest("/api/road-conditions/toggle", {
        method: "POST",
        body: {
          segment_id: seg.id,
          is_blocked: !seg.is_blocked,
          condition: !seg.is_blocked ? "Blocked" : "Clear",
          trigger_replan: !seg.is_blocked,
        },
      });
      setMessage(
        res.replan
          ? `Segment ${seg.segment_code} blocked — Route & Fleet Agents recalculated detour routes.`
          : `Segment ${seg.segment_code} marked ${res.is_blocked ? "Blocked" : "Clear"}.`
      );
      await onRefresh();
      // Re-run preview calculation to reflect road change immediately
      const preview = await apiRequest("/api/routes/calculate", {
        method: "POST",
        body: {
          warehouse_id: parseInt(warehouseId || warehouses[0]?.id || 1, 10),
          destination_lat: parseFloat(destLat),
          destination_lng: parseFloat(destLng),
          destination_name: destName,
        },
      });
      setCalcResult(preview);
    } catch (err) {
      setMessage(err.message);
    } finally {
      setBusyId(null);
    }
  };

  // Include calculated preview route as a synthetic map overlay when present
  const mapDeliveries = [...deliveries];
  if (calcResult) {
    mapDeliveries.unshift({
      id: -999,
      order_code: "PREVIEW-ROUTE",
      status: "Rerouted",
      warehouse_name: calcResult.origin_name,
      destination_name: calcResult.destination_name,
      distance_km: calcResult.distance_km,
      estimated_duration_min: calcResult.estimated_duration_min,
      route_provider: calcResult.route_provider,
      route_geometry: calcResult.route_geometry,
      alternative_routes: calcResult.alternative_routes,
    });
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-white flex items-center gap-2">
          <RouteIcon className="w-5 h-5 text-amber-400" /> Safe Emergency Route Planning &amp; Live Disaster Map
        </h1>
        <p className="text-xs text-slate-400">
          OSRM + deterministic Dijkstra corridor optimization. Block any road segment to watch the Route Agent compute alternative detours automatically.
        </p>
      </div>

      {message && (
        <div className="cmd-card p-3 border-amber-500/40 text-xs text-amber-200">{message}</div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        <form onSubmit={handleCalculate} className="cmd-card p-4 space-y-3">
          <h2 className="text-sm font-bold text-amber-300">Calculate Safe Relief Route</h2>
          <div>
            <label className="text-xs text-slate-400">Source Warehouse</label>
            <select
              className="cmd-input mt-1"
              value={warehouseId}
              onChange={(e) => setWarehouseId(e.target.value)}
            >
              {warehouses.map((w) => (
                <option key={w.id} value={w.id}>{w.name}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="text-xs text-slate-400">Destination Name</label>
            <input
              className="cmd-input mt-1"
              value={destName}
              onChange={(e) => setDestName(e.target.value)}
            />
          </div>
          <div className="grid grid-cols-2 gap-2">
            <div>
              <label className="text-xs text-slate-400">Dest Lat</label>
              <input className="cmd-input mt-1" value={destLat} onChange={(e) => setDestLat(e.target.value)} />
            </div>
            <div>
              <label className="text-xs text-slate-400">Dest Lng</label>
              <input className="cmd-input mt-1" value={destLng} onChange={(e) => setDestLng(e.target.value)} />
            </div>
          </div>
          <button type="submit" className="cmd-btn-primary w-full">
            Calculate Route &amp; Alternatives
          </button>

          {calcResult && (
            <div className="p-3 rounded-xl bg-slate-900/80 border border-slate-700 text-xs space-y-1.5">
              <div className="font-bold text-emerald-300">
                Primary: {calcResult.distance_km} km • {calcResult.estimated_duration_min} min
              </div>
              <div className="text-slate-400">Engine: {calcResult.route_provider}</div>
              <div className="text-amber-300/90 text-[11px]">{calcResult.route_safety_note}</div>
              {calcResult.alternative_routes?.map((alt, i) => (
                <div key={i} className="pt-1 border-t border-slate-800 text-purple-300">
                  Alternative #{i + 1}: {alt.distance_km} km • {alt.estimated_duration_min} min
                </div>
              ))}
            </div>
          )}
        </form>

        <div className="lg:col-span-2">
          <DisasterMapView
            incidents={incidents}
            warehouses={warehouses}
            vehicles={vehicles}
            deliveries={mapDeliveries}
            roadConditions={roadConditions}
            highlightedDeliveryId={calcResult ? -999 : highlightedDeliveryId}
            onSelectDelivery={(d) => setHighlightedDeliveryId(d.id)}
            heightClass="h-[460px]"
          />
        </div>
      </div>

      {/* Road Conditions Table */}
      <div className="cmd-card p-4">
        <h2 className="text-sm font-bold text-white mb-1">
          Simulated Road Corridor Conditions ({roadConditions.filter((r) => r.is_blocked).length} Blocked)
        </h2>
        <p className="text-[11px] text-amber-300/80 mb-3">
          Disclaimer: Road conditions below are simulated/unverified for planning drills; always confirm live emergency access with authorities.
        </p>
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-2.5">
          {roadConditions.map((seg) => (
            <div
              key={seg.id}
              className={`p-3 rounded-xl border flex items-center justify-between gap-2 text-xs ${
                seg.is_blocked
                  ? "bg-red-950/30 border-red-500/50"
                  : "bg-slate-900/70 border-slate-800"
              }`}
            >
              <div>
                <div className="font-semibold text-white">{seg.road_name}</div>
                <div className="text-[11px] text-slate-400">
                  {seg.segment_code} • <StatusBadge value={seg.is_blocked ? "Blocked" : "Clear"} />
                </div>
              </div>
              <button
                type="button"
                disabled={busyId === seg.id}
                onClick={() => handleToggleBlock(seg)}
                className={seg.is_blocked ? "cmd-btn-secondary !px-2.5 !py-1 text-xs" : "cmd-btn-danger !px-2.5 !py-1 text-xs"}
              >
                {seg.is_blocked ? (
                  <><CheckCircle className="w-3.5 h-3.5" /> Clear Road</>
                ) : (
                  <><AlertTriangle className="w-3.5 h-3.5" /> Block Road</>
                )}
              </button>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
