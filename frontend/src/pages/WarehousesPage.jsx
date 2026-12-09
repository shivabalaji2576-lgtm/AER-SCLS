import React, { useState } from "react";
import { AlertTriangle, Boxes, Edit3, History, MapPin, Plus, Trash2 } from "lucide-react";
import { apiRequest } from "../api/client";
import StatusBadge from "../components/StatusBadge";

const CATEGORIES = [
  "Drinking Water",
  "Food Packets",
  "Medicines",
  "First-Aid Kits",
  "Clothing",
  "Blankets",
  "Rescue Equipment",
  "Emergency Kits",
  "Hygiene Kits",
  "Medical Equipment",
  "Other Emergency Supplies",
];

export default function WarehousesPage({ warehouses = [], onRefresh }) {
  const [selectedWh, setSelectedWh] = useState(null);
  const [history, setHistory] = useState([]);
  const [nearestLat, setNearestLat] = useState("16.8220");
  const [nearestLng, setNearestLng] = useState("81.5310");
  const [nearestCat, setNearestCat] = useState("Medicines");
  const [nearestResults, setNearestResults] = useState(null);
  const [lowStockOnly, setLowStockOnly] = useState(false);
  const [editingWh, setEditingWh] = useState(null);
  const [message, setMessage] = useState("");
  const [whForm, setWhForm] = useState({
    name: "",
    address: "",
    latitude: "16.95",
    longitude: "81.78",
    manager_name: "",
    total_capacity: "40000",
  });
  const [invForm, setInvForm] = useState({
    warehouse_id: "",
    category: "Medicines",
    item_name: "Standard Medicines",
    quantity_delta: "250",
    operation: "add",
    expiry_date: "",
    notes: "Stock adjustment",
  });

  const activeWh = warehouses.find((w) => w.id === selectedWh) || warehouses[0];
  const visibleWarehouses = lowStockOnly
    ? warehouses.filter((w) => w.low_stock_count > 0)
    : warehouses;

  const handleSaveEditWarehouse = async (e) => {
    e.preventDefault();
    if (!editingWh) return;
    setMessage("");
    try {
      await apiRequest(`/api/warehouses/${editingWh.id}`, {
        method: "PUT",
        body: {
          name: editingWh.name,
          address: editingWh.address,
          manager_name: editingWh.manager_name,
          total_capacity: parseInt(editingWh.total_capacity, 10),
        },
      });
      setEditingWh(null);
      setMessage("Warehouse details updated.");
      await onRefresh();
    } catch (err) {
      setMessage(err.message);
    }
  };

  const handleDeleteWarehouse = async (whId, whName) => {
    setMessage("");
    try {
      await apiRequest(`/api/warehouses/${whId}`, { method: "DELETE" });
      setMessage(`Warehouse ${whName} deactivated.`);
      await onRefresh();
    } catch (err) {
      setMessage(err.message);
    }
  };

  const loadHistory = async (whId) => {
    setSelectedWh(whId);
    try {
      const rows = await apiRequest(`/api/warehouses/${whId}/history`);
      setHistory(rows);
    } catch (e) {
      setMessage(e.message);
    }
  };

  const handleCreateWarehouse = async (e) => {
    e.preventDefault();
    setMessage("");
    try {
      await apiRequest("/api/warehouses", {
        method: "POST",
        body: {
          ...whForm,
          latitude: parseFloat(whForm.latitude),
          longitude: parseFloat(whForm.longitude),
          total_capacity: parseInt(whForm.total_capacity, 10),
        },
      });
      setWhForm({
        name: "",
        address: "",
        latitude: "16.95",
        longitude: "81.78",
        manager_name: "",
        total_capacity: "40000",
      });
      setMessage("Warehouse added.");
      await onRefresh();
    } catch (e) {
      setMessage(e.message);
    }
  };

  const handleInventoryUpdate = async (e) => {
    e.preventDefault();
    const targetId = invForm.warehouse_id || activeWh?.id;
    if (!targetId) return;
    setMessage("");
    try {
      await apiRequest(`/api/warehouses/${targetId}/inventory`, {
        method: "PUT",
        body: {
          category: invForm.category,
          item_name: `Standard ${invForm.category}`,
          quantity_delta: parseInt(invForm.quantity_delta, 10),
          operation: invForm.operation,
          expiry_date: invForm.expiry_date || null,
          notes: invForm.notes,
        },
      });
      setMessage("Inventory updated transactionally.");
      await onRefresh();
      await loadHistory(targetId);
    } catch (e) {
      setMessage(e.message);
    }
  };

  const handleNearest = async () => {
    try {
      const res = await apiRequest(
        `/api/warehouses/nearest?lat=${nearestLat}&lng=${nearestLng}&category=${encodeURIComponent(
          nearestCat
        )}&min_qty=1`
      );
      setNearestResults(res);
    } catch (e) {
      setMessage(e.message);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-white flex items-center gap-2">
          <Boxes className="w-5 h-5 text-blue-400" /> Warehouse &amp; Emergency Inventory Management
        </h1>
        <p className="text-xs text-slate-400">
          Transactional inventory reservations, negative-stock protection, low-stock detection, nearest warehouse lookup, and full stock ledger.
        </p>
      </div>

      {message && (
        <div className="cmd-card p-3 border-amber-500/40 text-xs text-amber-200">{message}</div>
      )}

      {/* Nearest Suitable Warehouse Finder */}
      <div className="cmd-card p-4 flex flex-wrap items-end gap-3">
        <div>
          <label className="text-xs text-slate-400">Target Lat</label>
          <input className="cmd-input mt-1 w-28" value={nearestLat} onChange={(e) => setNearestLat(e.target.value)} />
        </div>
        <div>
          <label className="text-xs text-slate-400">Target Lng</label>
          <input className="cmd-input mt-1 w-28" value={nearestLng} onChange={(e) => setNearestLng(e.target.value)} />
        </div>
        <div>
          <label className="text-xs text-slate-400">Supply Category</label>
          <select className="cmd-input mt-1" value={nearestCat} onChange={(e) => setNearestCat(e.target.value)}>
            {CATEGORIES.map((c) => (
              <option key={c}>{c}</option>
            ))}
          </select>
        </div>
        <button type="button" onClick={handleNearest} className="cmd-btn-primary">
          <MapPin className="w-4 h-4" /> Find Nearest Suitable Warehouse
        </button>
        {nearestResults && (
          <div className="w-full flex flex-wrap gap-2 mt-2">
            {nearestResults.map((r, i) => (
              <div
                key={r.warehouse_id}
                className="px-3 py-1.5 rounded-xl bg-slate-900 border border-blue-500/40 text-xs"
              >
                <span className="font-bold text-blue-300">#{i + 1} {r.name}</span> • {r.distance_km} km •{" "}
                <span className="text-emerald-300">{r.matching_available_stock} avail</span>
              </div>
            ))}
          </div>
        )}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        {/* Warehouse Cards */}
        <div className="lg:col-span-2 space-y-4">
          <div className="flex items-center justify-between">
            <span className="text-xs text-slate-300">
              Showing {visibleWarehouses.length} active warehouse(s)
            </span>
            <label className="flex items-center gap-2 text-xs text-slate-300 cursor-pointer">
              <input
                type="checkbox"
                checked={lowStockOnly}
                onChange={(e) => setLowStockOnly(e.target.checked)}
              />
              Show low-stock warehouses only
            </label>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {visibleWarehouses.map((w) => (
              <div
                key={w.id}
                onClick={() => loadHistory(w.id)}
                className={`cmd-card p-4 cursor-pointer transition-all ${
                  activeWh?.id === w.id ? "border-amber-400" : "hover:border-slate-600"
                }`}
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="text-xs font-mono text-blue-400">{w.warehouse_code}</div>
                    <h3 className="text-sm font-bold text-white">{w.name}</h3>
                    <div className="text-[11px] text-slate-300">{w.address}</div>
                    <div className="text-[11px] text-slate-400 mt-0.5">Manager: {w.manager_name}</div>
                  </div>
                  <div className="flex flex-col items-end gap-1">
                    {w.low_stock_count > 0 && (
                      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold bg-yellow-500/20 text-yellow-300 border border-yellow-500/40">
                        <AlertTriangle className="w-3 h-3" /> {w.low_stock_count} Low
                      </span>
                    )}
                    <div className="flex gap-1" onClick={(e) => e.stopPropagation()}>
                      <button
                        type="button"
                        aria-label={`Edit ${w.name}`}
                        onClick={() => setEditingWh({ ...w })}
                        className="p-1 rounded bg-slate-800 hover:text-amber-300 text-slate-300"
                      >
                        <Edit3 className="w-3 h-3" />
                      </button>
                      <button
                        type="button"
                        aria-label={`Deactivate ${w.name}`}
                        onClick={() => handleDeleteWarehouse(w.id, w.name)}
                        className="p-1 rounded bg-slate-800 hover:text-red-400 text-slate-300"
                      >
                        <Trash2 className="w-3 h-3" />
                      </button>
                    </div>
                  </div>
                </div>
                <div className="grid grid-cols-3 gap-2 mt-3 text-center text-xs bg-slate-900/80 p-2 rounded-xl">
                  <div>
                    <div className="text-slate-400 text-[10px]">Current</div>
                    <div className="font-bold text-white">{w.total_current_stock.toLocaleString()}</div>
                  </div>
                  <div>
                    <div className="text-slate-400 text-[10px]">Reserved</div>
                    <div className="font-bold text-amber-300">{w.total_reserved_stock.toLocaleString()}</div>
                  </div>
                  <div>
                    <div className="text-slate-400 text-[10px]">Available</div>
                    <div className="font-bold text-emerald-400">{w.total_available_stock.toLocaleString()}</div>
                  </div>
                </div>
              </div>
            ))}
          </div>

          {/* Edit Warehouse Inline Panel */}
          {editingWh && (
            <form onSubmit={handleSaveEditWarehouse} className="cmd-card p-4 border-amber-400/50 space-y-2.5">
              <div className="flex justify-between items-center">
                <h3 className="text-sm font-bold text-amber-300">Edit Warehouse ({editingWh.warehouse_code})</h3>
                <button type="button" onClick={() => setEditingWh(null)} className="text-xs text-slate-300">Cancel</button>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                <input
                  required
                  className="cmd-input"
                  value={editingWh.name}
                  onChange={(e) => setEditingWh({ ...editingWh, name: e.target.value })}
                />
                <input
                  required
                  className="cmd-input"
                  value={editingWh.manager_name}
                  onChange={(e) => setEditingWh({ ...editingWh, manager_name: e.target.value })}
                />
                <input
                  required
                  className="cmd-input"
                  value={editingWh.address}
                  onChange={(e) => setEditingWh({ ...editingWh, address: e.target.value })}
                />
                <input
                  required
                  type="number"
                  className="cmd-input"
                  value={editingWh.total_capacity}
                  onChange={(e) => setEditingWh({ ...editingWh, total_capacity: e.target.value })}
                />
              </div>
              <button type="submit" className="cmd-btn-primary text-xs">Save Warehouse Changes</button>
            </form>
          )}

          {/* Active Warehouse Inventory Table */}
          {activeWh && (
            <div className="cmd-card p-4">
              <h2 className="text-sm font-bold text-white mb-3">
                Stock Breakdown — {activeWh.name}
              </h2>
              <div className="overflow-x-auto">
                <table className="w-full text-xs text-left">
                    <thead className="text-slate-400 border-b border-slate-800">
                    <tr>
                      <th className="py-2">Category</th>
                      <th className="py-2">Current</th>
                      <th className="py-2">Reserved</th>
                      <th className="py-2">Available</th>
                      <th className="py-2">Expiry / Updated</th>
                      <th className="py-2">Status</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/70">
                    {activeWh.inventory_items.map((it) => (
                      <tr key={it.id}>
                        <td className="py-2 font-medium text-slate-200">{it.category}</td>
                        <td className="py-2">{it.current_stock.toLocaleString()} {it.unit}</td>
                        <td className="py-2 text-amber-300">{it.reserved_stock.toLocaleString()}</td>
                        <td className="py-2 text-emerald-300 font-semibold">{it.available_stock.toLocaleString()}</td>
                        <td className="py-2 text-[11px] text-slate-300">
                          <div>{it.expiry_date ? `Exp: ${it.expiry_date}` : "Non-perishable"}</div>
                          <div className="text-[10px] text-slate-400">
                            {it.updated_at ? new Date(it.updated_at).toLocaleDateString() : ""}
                          </div>
                        </td>
                        <td className="py-2">
                          <StatusBadge value={it.is_low_stock ? "warning" : "Available"} label={it.is_low_stock ? "Low Stock" : "Healthy"} />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>

        {/* Right Forms + Stock History */}
        <div className="space-y-4">
          <form onSubmit={handleInventoryUpdate} className="cmd-card p-4 space-y-3">
            <h2 className="text-sm font-bold text-amber-300">Update Warehouse Stock</h2>
            <select
              className="cmd-input"
              value={invForm.warehouse_id || activeWh?.id || ""}
              onChange={(e) => setInvForm({ ...invForm, warehouse_id: e.target.value })}
            >
              {warehouses.map((w) => (
                <option key={w.id} value={w.id}>{w.name}</option>
              ))}
            </select>
            <select
              className="cmd-input"
              value={invForm.category}
              onChange={(e) => setInvForm({ ...invForm, category: e.target.value })}
            >
              {CATEGORIES.map((c) => (
                <option key={c}>{c}</option>
              ))}
            </select>
            <div className="grid grid-cols-2 gap-2">
              <select
                className="cmd-input"
                value={invForm.operation}
                onChange={(e) => setInvForm({ ...invForm, operation: e.target.value })}
              >
                <option value="add">Add Stock</option>
                <option value="remove">Remove Stock</option>
                <option value="set">Set Exact Level</option>
              </select>
              <input
                type="number"
                min="0"
                required
                className="cmd-input"
                value={invForm.quantity_delta}
                onChange={(e) => setInvForm({ ...invForm, quantity_delta: e.target.value })}
              />
            </div>
            <input
              className="cmd-input"
              placeholder="Expiry Date (YYYY-MM-DD, optional)"
              value={invForm.expiry_date}
              onChange={(e) => setInvForm({ ...invForm, expiry_date: e.target.value })}
            />
            <input
              className="cmd-input"
              placeholder="Audit note"
              value={invForm.notes}
              onChange={(e) => setInvForm({ ...invForm, notes: e.target.value })}
            />
            <button type="submit" className="cmd-btn-primary w-full">Apply Stock Transaction</button>
          </form>

          <form onSubmit={handleCreateWarehouse} className="cmd-card p-4 space-y-2.5">
            <h2 className="text-sm font-bold text-blue-300 flex items-center gap-1.5">
              <Plus className="w-4 h-4" /> Register New Warehouse
            </h2>
            <input
              required
              className="cmd-input"
              placeholder="Warehouse Name"
              value={whForm.name}
              onChange={(e) => setWhForm({ ...whForm, name: e.target.value })}
            />
            <input
              required
              className="cmd-input"
              placeholder="Address"
              value={whForm.address}
              onChange={(e) => setWhForm({ ...whForm, address: e.target.value })}
            />
            <div className="grid grid-cols-2 gap-2">
              <input
                required
                type="number"
                step="0.0001"
                className="cmd-input"
                placeholder="Latitude"
                value={whForm.latitude}
                onChange={(e) => setWhForm({ ...whForm, latitude: e.target.value })}
              />
              <input
                required
                type="number"
                step="0.0001"
                className="cmd-input"
                placeholder="Longitude"
                value={whForm.longitude}
                onChange={(e) => setWhForm({ ...whForm, longitude: e.target.value })}
              />
            </div>
            <div className="grid grid-cols-2 gap-2">
              <input
                required
                className="cmd-input"
                placeholder="Manager Name"
                value={whForm.manager_name}
                onChange={(e) => setWhForm({ ...whForm, manager_name: e.target.value })}
              />
              <input
                required
                type="number"
                className="cmd-input"
                placeholder="Capacity"
                value={whForm.total_capacity}
                onChange={(e) => setWhForm({ ...whForm, total_capacity: e.target.value })}
              />
            </div>
            <button type="submit" className="cmd-btn-secondary w-full">Add Warehouse</button>
          </form>

          {/* Stock History */}
          <div className="cmd-card p-4">
            <h3 className="text-xs font-bold text-slate-200 mb-2 flex items-center gap-1.5">
              <History className="w-3.5 h-3.5 text-amber-400" /> Stock Audit History
            </h3>
            <div className="space-y-2 max-h-52 overflow-y-auto text-[11px]">
              {history.length === 0 ? (
                <div className="text-slate-500">Select a warehouse card to inspect stock transactions.</div>
              ) : (
                history.map((h) => (
                  <div key={h.id} className="p-2 rounded-lg bg-slate-900/70 border border-slate-800">
                    <div className="flex justify-between font-semibold">
                      <span className="text-amber-300">{h.transaction_type}</span>
                      <span className={h.quantity_change >= 0 ? "text-emerald-400" : "text-orange-400"}>
                        {h.quantity_change >= 0 ? `+${h.quantity_change}` : h.quantity_change}
                      </span>
                    </div>
                    <div className="text-slate-400">{h.notes}</div>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
