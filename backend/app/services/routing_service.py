"""Deterministic road-network Dijkstra routing + optional OSRM geometry lookup."""

import heapq
import math
from typing import Any, Dict, List, Optional, Tuple
import httpx
from sqlalchemy.orm import Session

from app.config import settings
from app.models import RoadCondition


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Great-circle distance in kilometers between two WGS84 coordinates."""
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return r * (2 * math.atan2(math.sqrt(a), math.sqrt(1 - a)))


# Fixed regional corridor junctions used alongside warehouse/village nodes
REGIONAL_NODES: Dict[str, Tuple[float, float]] = {
    "WH_VIJAYAWADA": (16.5062, 80.6480),
    "WH_HYDERABAD": (17.3850, 78.4867),
    "WH_VIZAG": (17.6868, 83.2185),
    "WH_TIRUPATI": (13.6288, 79.4192),
    "JCT_ELURU": (16.7107, 81.0952),
    "JCT_RAJAHMUNDRY": (17.0005, 81.8040),
    "JCT_KAKINADA": (16.9891, 82.2475),
    "JCT_KHAMMAM": (17.2473, 80.1514),
    "JCT_BHADRACHALAM": (17.6688, 80.8936),
    "JCT_GUNTUR": (16.3067, 80.4365),
    "JCT_ONGOLE": (15.5057, 80.0499),
    "JCT_NELLORE": (14.4426, 79.9865),
    "JCT_NARSAPUR": (16.4330, 81.6960),
    "VILLAGE_A": (16.8220, 81.5310),  # Kovvur / Godavari Village A
    "VILLAGE_B": (16.7650, 81.6820),  # Tanuku-Godavari Village B
    "VILLAGE_C": (16.6540, 81.7920),  # Palakollu-Delta Village C
    "ZONE_CYCLONE": (17.1200, 82.3400),
    "ZONE_LANDSLIDE": (17.8100, 82.6500),
}


def _nearest_graph_node(lat: float, lng: float) -> Tuple[str, float]:
    best_name = "WH_VIJAYAWADA"
    best_dist = float("inf")
    for name, (nlat, nlng) in REGIONAL_NODES.items():
        d = haversine_km(lat, lng, nlat, nlng)
        if d < best_dist:
            best_dist = d
            best_name = name
    return best_name, best_dist


def _build_graph(
    road_rows: List[RoadCondition],
    penalties: Optional[Dict[str, float]] = None,
) -> Dict[str, List[Tuple[str, float, str, bool]]]:
    """Construct an undirected weighted adjacency graph from DB road segments."""
    penalties = penalties or {}
    adj: Dict[str, List[Tuple[str, float, str, bool]]] = {k: [] for k in REGIONAL_NODES}
    for row in road_rows:
        if row.is_blocked:
            continue
        dist = haversine_km(row.start_lat, row.start_lng, row.end_lat, row.end_lng)
        # Road condition speed factor
        factor = 1.0
        if row.condition == "Congested":
            factor = 1.45
        elif row.condition == "Flooded":
            factor = 2.1
        weight = max(0.5, dist * 1.18 * factor) * penalties.get(row.segment_code, 1.0)
        adj.setdefault(row.from_node, []).append((row.to_node, weight, row.segment_code, True))
        adj.setdefault(row.to_node, []).append((row.from_node, weight, row.segment_code, True))
    return adj


def _dijkstra(
    adj: Dict[str, List[Tuple[str, float, str, bool]]],
    start: str,
    goal: str,
) -> Optional[Tuple[List[str], List[str], float]]:
    if start == goal:
        return [start], [], 0.0
    pq: List[Tuple[float, str, List[str], List[str]]] = [(0.0, start, [start], [])]
    visited: Dict[str, float] = {}
    while pq:
        cost, node, path, segs = heapq.heappop(pq)
        if node == goal:
            return path, segs, cost
        if cost > visited.get(node, float("inf")):
            continue
        visited[node] = cost
        for nxt, w, seg_code, _ in adj.get(node, []):
            nc = cost + w
            if nc < visited.get(nxt, float("inf")):
                heapq.heappush(pq, (nc, nxt, path + [nxt], segs + [seg_code]))
    return None


def _try_osrm_route(
    origin_lat: float,
    origin_lng: float,
    dest_lat: float,
    dest_lng: float,
) -> Optional[Dict[str, Any]]:
    """Query public OSRM API for true road geometry when internet is available."""
    url = (
        f"{settings.OSRM_BASE_URL.rstrip('/')}/route/v1/driving/"
        f"{origin_lng:.5f},{origin_lat:.5f};{dest_lng:.5f},{dest_lat:.5f}"
    )
    try:
        with httpx.Client(timeout=3.5) as client:
            resp = client.get(url, params={"overview": "simplified", "geometries": "geojson"})
            resp.raise_for_status()
            data = resp.json()
        routes = data.get("routes") or []
        if not routes:
            return None
        r0 = routes[0]
        coords = [[pt[1], pt[0]] for pt in r0["geometry"]["coordinates"]]
        return {
            "geometry": coords,
            "distance_km": round(float(r0["distance"]) / 1000.0, 2),
            "duration_min": round(float(r0["duration"]) / 60.0, 1),
        }
    except Exception:
        return None


def calculate_safe_route(
    db: Session,
    origin_lat: float,
    origin_lng: float,
    dest_lat: float,
    dest_lng: float,
    origin_name: str = "Warehouse",
    dest_name: str = "Destination",
    allow_osrm_when_clear: bool = True,
) -> Dict[str, Any]:
    """Calculate optimal route avoiding blocked roads plus alternative routes."""
    road_rows = db.query(RoadCondition).all()
    blocked_segments = [r for r in road_rows if r.is_blocked]

    start_node, start_offset_km = _nearest_graph_node(origin_lat, origin_lng)
    end_node, end_offset_km = _nearest_graph_node(dest_lat, dest_lng)

    adj_primary = _build_graph(road_rows)
    primary = _dijkstra(adj_primary, start_node, end_node)

    routes_out: List[Dict[str, Any]] = []

    if primary is not None:
        node_path, seg_codes, graph_cost = primary
        geom: List[List[float]] = [[origin_lat, origin_lng]]
        for n in node_path:
            lat, lng = REGIONAL_NODES[n]
            if geom[-1] != [lat, lng]:
                geom.append([lat, lng])
        if geom[-1] != [dest_lat, dest_lng]:
            geom.append([dest_lat, dest_lng])

        # Compute actual polyline distance (km)
        total_km = 0.0
        for i in range(len(geom) - 1):
            total_km += haversine_km(geom[i][0], geom[i][1], geom[i + 1][0], geom[i + 1][1])
        total_km = round(max(1.0, total_km * 1.12), 2)
        avg_speed_kmh = 46.0 if not blocked_segments else 40.0
        est_min = round((total_km / avg_speed_kmh) * 60.0, 1)

        provider = "local_graph_dijkstra"
        # Enrich with OSRM only if no segments on this regional graph are blocked
        if allow_osrm_when_clear and not blocked_segments:
            osrm_res = _try_osrm_route(origin_lat, origin_lng, dest_lat, dest_lng)
            if osrm_res:
                geom = osrm_res["geometry"]
                total_km = osrm_res["distance_km"]
                est_min = osrm_res["duration_min"]
                provider = "osrm_with_road_safety_check"

        routes_out.append(
            {
                "route_label": "Primary Recommended Route",
                "node_path": node_path,
                "segments_used": seg_codes,
                "geometry": geom,
                "distance_km": total_km,
                "estimated_duration_min": est_min,
                "provider": provider,
                "avoids_blocked_segments": True,
            }
        )

        # Calculate an alternative route by penalizing middle segments of primary route
        if seg_codes:
            penalties = {sc: 4.5 for sc in seg_codes}
            adj_alt = _build_graph(road_rows, penalties=penalties)
            alt = _dijkstra(adj_alt, start_node, end_node)
            if alt is not None and alt[1] != seg_codes:
                alt_nodes, alt_segs, _ = alt
                alt_geom = [[origin_lat, origin_lng]]
                for n in alt_nodes:
                    lat, lng = REGIONAL_NODES[n]
                    if alt_geom[-1] != [lat, lng]:
                        alt_geom.append([lat, lng])
                if alt_geom[-1] != [dest_lat, dest_lng]:
                    alt_geom.append([dest_lat, dest_lng])
                alt_km = 0.0
                for i in range(len(alt_geom) - 1):
                    alt_km += haversine_km(
                        alt_geom[i][0], alt_geom[i][1], alt_geom[i + 1][0], alt_geom[i + 1][1]
                    )
                alt_km = round(max(1.0, alt_km * 1.12), 2)
                routes_out.append(
                    {
                        "route_label": "Alternative Contingency Corridor",
                        "node_path": alt_nodes,
                        "segments_used": alt_segs,
                        "geometry": alt_geom,
                        "distance_km": alt_km,
                        "estimated_duration_min": round((alt_km / 42.0) * 60.0, 1),
                        "provider": "local_graph_dijkstra",
                        "avoids_blocked_segments": True,
                    }
                )

    if not routes_out:
        # Direct aerial/emergency fallback when all road segments are cut off
        direct_km = round(haversine_km(origin_lat, origin_lng, dest_lat, dest_lng) * 1.25, 2)
        routes_out.append(
            {
                "route_label": "Emergency Fallback Corridor (Road Graph Partitioned)",
                "node_path": [start_node, end_node],
                "segments_used": [],
                "geometry": [[origin_lat, origin_lng], [dest_lat, dest_lng]],
                "distance_km": max(1.0, direct_km),
                "estimated_duration_min": round((max(1.0, direct_km) / 28.0) * 60.0, 1),
                "provider": "haversine_fallback",
                "avoids_blocked_segments": False,
            }
        )

    best = routes_out[0]
    safety_note = (
        f"Simulated road conditions active ({len(blocked_segments)} blocked segment(s) avoided). "
        "Standard mapping does not verify real-world disaster safety; confirm field clearance."
    )
    return {
        "origin_name": origin_name,
        "destination_name": dest_name,
        "distance_km": best["distance_km"],
        "estimated_duration_min": best["estimated_duration_min"],
        "route_geometry": best["geometry"],
        "route_provider": best["provider"],
        "alternative_routes": routes_out[1:],
        "all_routes": routes_out,
        "blocked_segments_count": len(blocked_segments),
        "blocked_segments": [
            {
                "id": b.id,
                "segment_code": b.segment_code,
                "road_name": b.road_name,
                "condition": b.condition,
                "is_simulated": b.is_simulated,
            }
            for b in blocked_segments
        ],
        "route_safety_note": safety_note,
    }
