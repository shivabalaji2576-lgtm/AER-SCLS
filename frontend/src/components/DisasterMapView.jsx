import React, { useEffect, useRef } from "react";
import L from "leaflet";

function makeBadgeIcon(color, text, ring = "#020617") {
  return L.divIcon({
    className: "custom-rescueswarm-marker",
    html: `<div style="background:${color};color:#020617;border:2px solid ${ring};width:28px;height:28px;border-radius:9999px;display:flex;align-items:center;justify-content:center;font-weight:800;font-size:11px;box-shadow:0 2px 10px rgba(0,0,0,0.65);">${text}</div>`,
    iconSize: [28, 28],
    iconAnchor: [14, 14],
    popupAnchor: [0, -14],
  });
}

export default function DisasterMapView({
  incidents = [],
  warehouses = [],
  vehicles = [],
  deliveries = [],
  roadConditions = [],
  highlightedDeliveryId = null,
  onSelectDelivery = null,
  heightClass = "h-[460px]",
}) {
  const mapRef = useRef(null);
  const instanceRef = useRef(null);
  const layerGroupRef = useRef(null);

  useEffect(() => {
    if (!mapRef.current || instanceRef.current) return;
    const map = L.map(mapRef.current, {
      center: [16.75, 81.1],
      zoom: 7,
      zoomControl: true,
    });
    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "&copy; OpenStreetMap contributors | Simulated Disaster Telemetry",
      maxZoom: 18,
    }).addTo(map);
    layerGroupRef.current = L.layerGroup().addTo(map);
    instanceRef.current = map;

    return () => {
      map.remove();
      instanceRef.current = null;
    };
  }, []);

  useEffect(() => {
    const group = layerGroupRef.current;
    const map = instanceRef.current;
    if (!group || !map) return;
    group.clearLayers();

    // 1. Road corridors & blocked roads
    roadConditions.forEach((seg) => {
      const coords = [
        [seg.start_lat, seg.start_lng],
        [seg.end_lat, seg.end_lng],
      ];
      if (seg.is_blocked) {
        L.polyline(coords, {
          color: "#ef4444",
          weight: 4,
          dashArray: "6, 8",
          opacity: 0.9,
        })
          .bindPopup(
            `<div><strong style="color:#f87171">BLOCKED ROAD (SIMULATED)</strong><br/>${seg.road_name}<br/><small>${seg.segment_code} • ${seg.condition}</small></div>`
          )
          .addTo(group);
        L.marker([seg.midpoint_lat, seg.midpoint_lng], {
          icon: makeBadgeIcon("#ef4444", "✕", "#fef2f2"),
        })
          .bindPopup(
            `<div><strong style="color:#f87171">Blocked Segment</strong><br/>${seg.road_name}<br/><small>${seg.verified_source}</small></div>`
          )
          .addTo(group);
      } else {
        L.polyline(coords, {
          color: "#334155",
          weight: 2,
          opacity: 0.45,
        }).addTo(group);
      }
    });

    // 2. Delivery routes (highlighted route stands out)
    deliveries.forEach((d) => {
      const geom = d.route_geometry || [];
      if (geom.length < 2) return;
      const isHighlighted = highlightedDeliveryId === d.id;
      const routeColor =
        d.status === "Delivered"
          ? "#22c55e"
          : d.status === "Rerouted"
          ? "#f97316"
          : isHighlighted
          ? "#facc15"
          : "#3b82f6";

      const line = L.polyline(geom, {
        color: routeColor,
        weight: isHighlighted ? 6 : 3.5,
        opacity: isHighlighted ? 1 : 0.78,
      })
        .bindPopup(
          `<div>
            <strong>${d.order_code} (${d.status})</strong><br/>
            From: ${d.warehouse_name || "Warehouse"}<br/>
            To: ${d.destination_name || "Destination"}<br/>
            Distance: ${d.distance_km} km • ETA: ${d.estimated_duration_min} min<br/>
            Vehicle: ${d.vehicle?.vehicle_code || "Pending"}<br/>
            <small>${d.route_provider}</small>
          </div>`
        )
        .addTo(group);
      if (onSelectDelivery) {
        line.on("click", () => onSelectDelivery(d));
      }

      if (isHighlighted && d.alternative_routes?.length) {
        d.alternative_routes.forEach((alt) => {
          if (alt.geometry?.length >= 2) {
            L.polyline(alt.geometry, {
              color: "#a855f7",
              weight: 3,
              dashArray: "5, 6",
              opacity: 0.85,
            })
              .bindPopup(
                `<div><strong>Alternative Route</strong><br/>${alt.distance_km} km • ${alt.estimated_duration_min} min</div>`
              )
              .addTo(group);
          }
        });
      }
    });

    // 3. Warehouses
    warehouses.forEach((w) => {
      L.marker([w.latitude, w.longitude], {
        icon: makeBadgeIcon("#3b82f6", "WH", "#dbeafe"),
      })
        .bindPopup(
          `<div>
            <strong style="color:#60a5fa">${w.name}</strong><br/>
            Code: ${w.warehouse_code}<br/>
            Available Stock: ${(w.total_available_stock || 0).toLocaleString()} units<br/>
            Manager: ${w.manager_name}
          </div>`
        )
        .addTo(group);
    });

    // 4. Disaster incidents & affected villages
    incidents.forEach((inc) => {
      const sevColor =
        inc.severity === "Critical"
          ? "#ef4444"
          : inc.severity === "High"
          ? "#f97316"
          : "#eab308";
      L.marker([inc.latitude, inc.longitude], {
        icon: makeBadgeIcon(sevColor, "!", "#fef2f2"),
      })
        .bindPopup(
          `<div>
            <strong style="color:${sevColor}">${inc.title}</strong><br/>
            Type: ${inc.disaster_type} • Severity: ${inc.severity}<br/>
            Population: ${inc.population_affected}<br/>
            <small>${inc.is_simulated ? "SIMULATED INCIDENT" : "LIVE INCIDENT"}</small>
          </div>`
        )
        .addTo(group);

      (inc.affected_locations || []).forEach((loc) => {
        L.circleMarker([loc.latitude, loc.longitude], {
          radius: 7,
          color: "#f97316",
          fillColor: "#fb923c",
          fillOpacity: 0.75,
        })
          .bindPopup(
            `<div>
              <strong style="color:#fbbf24">${loc.name}</strong> (${loc.location_type})<br/>
              Priority: ${loc.priority} • Pop: ${loc.population_affected}<br/>
              Access: ${loc.access_status}
            </div>`
          )
          .addTo(group);
      });
    });

    // 5. Emergency vehicles
    vehicles.forEach((v) => {
      const color =
        v.operational_status === "Breakdown"
          ? "#ef4444"
          : v.availability_status === "In Transit"
          ? "#facc15"
          : v.availability_status === "Assigned"
          ? "#a855f7"
          : "#22c55e";
      const assignedOrder = deliveries.find((d) => d.vehicle_id === v.id && d.status !== "Delivered");
      const m = L.marker([v.latitude, v.longitude], {
        icon: makeBadgeIcon(color, "V", "#0f172a"),
      })
        .bindPopup(
          `<div>
            <strong style="color:#fbbf24">${v.vehicle_code} (${v.vehicle_type})</strong><br/>
            Reg: ${v.registration_number}<br/>
            Status: ${v.availability_status} / ${v.operational_status}<br/>
            Capacity: ${v.load_capacity_kg} kg<br/>
            Driver: ${v.driver?.name || "Unassigned"}<br/>
            ${assignedOrder ? `Assigned Order: ${assignedOrder.order_code} → ${assignedOrder.destination_name}<br/>` : ""}
            <small>${v.is_simulated_gps ? "Simulated GPS Telemetry" : "Live GPS"}</small>
          </div>`
        )
        .addTo(group);
      if (assignedOrder && onSelectDelivery) {
        m.on("click", () => onSelectDelivery(assignedOrder));
      }
    });
  }, [incidents, warehouses, vehicles, deliveries, roadConditions, highlightedDeliveryId, onSelectDelivery]);

  return (
    <div className="cmd-card overflow-hidden">
      <div className="flex flex-wrap items-center justify-between gap-2 px-4 py-2.5 border-b border-slate-800 bg-slate-950/60">
        <div className="text-xs font-semibold text-slate-200">
          Interactive Disaster & Relief Corridor Map (Leaflet + OpenStreetMap)
        </div>
        <div className="flex flex-wrap items-center gap-3 text-[11px] text-slate-300">
          <span className="inline-flex items-center gap-1">
            <span className="w-2.5 h-2.5 rounded-full bg-red-500 inline-block" /> Incident / Blocked
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="w-2.5 h-2.5 rounded-full bg-orange-400 inline-block" /> Village
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="w-2.5 h-2.5 rounded-full bg-blue-500 inline-block" /> Warehouse
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="w-2.5 h-2.5 rounded-full bg-emerald-400 inline-block" /> Available Vehicle
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="w-2.5 h-2.5 rounded-full bg-amber-400 inline-block" /> Active Route / Transit
          </span>
        </div>
      </div>
      <div ref={mapRef} className={`w-full ${heightClass}`} />
    </div>
  );
}
