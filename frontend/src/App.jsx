import React, { useCallback, useEffect, useState } from "react";
import { apiRequest } from "./api/client";
import Layout from "./components/Layout";
import { AuthProvider } from "./context/AuthContext";
import AIModelControlPage from "./pages/AIModelControlPage";
import AgentSwarmPage from "./pages/AgentSwarmPage";
import CommandDashboard from "./pages/CommandDashboard";
import DeliveriesPage from "./pages/DeliveriesPage";
import DisasterMonitor from "./pages/DisasterMonitor";
import FleetPage from "./pages/FleetPage";
import LoginModal from "./pages/LoginModal";
import PartnersAndAboutPage from "./pages/PartnersAndAboutPage";
import RoutePlannerPage from "./pages/RoutePlannerPage";
import SimulationLabPage from "./pages/SimulationLabPage";
import SupplyRequestsPage from "./pages/SupplyRequestsPage";
import WarehousesPage from "./pages/WarehousesPage";

function RescueSwarmApp() {
  const [activePage, setActivePage] = useState("dashboard");
  const [loginOpen, setLoginOpen] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [approvingRunId, setApprovingRunId] = useState(null);

  const [summary, setSummary] = useState(null);
  const [incidents, setIncidents] = useState([]);
  const [warehouses, setWarehouses] = useState([]);
  const [vehicles, setVehicles] = useState([]);
  const [requests, setRequests] = useState([]);
  const [deliveries, setDeliveries] = useState([]);
  const [roadConditions, setRoadConditions] = useState([]);
  const [modelsStatus, setModelsStatus] = useState(null);
  const [agentsStatus, setAgentsStatus] = useState([]);
  const [agentActivity, setAgentActivity] = useState([]);
  const [simEvents, setSimEvents] = useState([]);
  const [simPaused, setSimPaused] = useState(false);
  const [workflows, setWorkflows] = useState([]);
  const [notifications, setNotifications] = useState({ unread_count: 0, items: [] });
  const [partners, setPartners] = useState([]);

  const refreshAll = useCallback(async () => {
    try {
      const [
        sumRes,
        incRes,
        whRes,
        vehRes,
        reqRes,
        delRes,
        roadRes,
        modRes,
        agStRes,
        agActRes,
        simRes,
        simStatusRes,
        wfRes,
        notifRes,
        partRes,
      ] = await Promise.all([
        apiRequest("/api/dashboard/summary"),
        apiRequest("/api/incidents?page_size=100"),
        apiRequest("/api/warehouses"),
        apiRequest("/api/vehicles"),
        apiRequest("/api/supply-requests"),
        apiRequest("/api/deliveries"),
        apiRequest("/api/road-conditions"),
        apiRequest("/api/models/status"),
        apiRequest("/api/agents/status"),
        apiRequest("/api/agents/activity?limit=60"),
        apiRequest("/api/simulation/events"),
        apiRequest("/api/simulation/status"),
        apiRequest("/api/emergency/workflows"),
        apiRequest("/api/notifications"),
        apiRequest("/api/partners"),
      ]);
      setSummary(sumRes);
      setIncidents(incRes.items || []);
      setWarehouses(whRes);
      setVehicles(vehRes);
      setRequests(reqRes);
      setDeliveries(delRes);
      setRoadConditions(roadRes);
      setModelsStatus(modRes);
      setAgentsStatus(agStRes);
      setAgentActivity(agActRes);
      setSimEvents(simRes);
      setSimPaused(Boolean(simStatusRes?.paused));
      setWorkflows(wfRes);
      setNotifications(notifRes);
      setPartners(partRes);
      setError("");
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshAll();
    const interval = setInterval(refreshAll, 15000);
    let ws;
    try {
      const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
      ws = new WebSocket(`${proto}//${window.location.host}/ws/live`);
      ws.onmessage = () => {
        refreshAll();
      };
    } catch {
      // WebSocket optional when running behind plain static server
    }
    return () => {
      clearInterval(interval);
      if (ws && ws.readyState < 2) ws.close();
    };
  }, [refreshAll]);

  const handleApproveWorkflow = async (workflowRunId) => {
    setApprovingRunId(workflowRunId);
    try {
      await apiRequest("/api/emergency/dispatch", {
        method: "POST",
        body: { workflow_run_id: workflowRunId, approve_human_gate: true },
      });
      await refreshAll();
    } catch (err) {
      setError(err.message);
    } finally {
      setApprovingRunId(null);
    }
  };

  const handleResetDemo = async () => {
    await apiRequest("/api/simulation/reset", { method: "POST" });
    await refreshAll();
  };

  const handleMarkRead = async (id) => {
    await apiRequest(`/api/notifications/${id}/read`, { method: "POST" });
    await refreshAll();
  };

  const handleMarkAllRead = async () => {
    await apiRequest("/api/notifications/read-all", { method: "POST" });
    await refreshAll();
  };

  return (
    <Layout
      activePage={activePage}
      onNavigate={setActivePage}
      notifications={notifications}
      onMarkRead={handleMarkRead}
      onMarkAllRead={handleMarkAllRead}
      onResetDemo={handleResetDemo}
      onOpenLogin={() => setLoginOpen(true)}
      demoMode={summary?.demo_mode ?? true}
    >
      {activePage === "dashboard" && (
        <CommandDashboard
          summary={summary}
          loading={loading}
          error={error}
          onNavigate={setActivePage}
          onApproveWorkflow={handleApproveWorkflow}
          approvingRunId={approvingRunId}
        />
      )}
      {activePage === "agents" && (
        <AgentSwarmPage
          agentsStatus={agentsStatus}
          agentActivity={agentActivity}
          workflows={workflows}
          onApproveWorkflow={handleApproveWorkflow}
        />
      )}
      {activePage === "simulation" && (
        <SimulationLabPage
          simEvents={simEvents}
          simPaused={simPaused}
          onRefresh={refreshAll}
          onNavigate={setActivePage}
          onApproveWorkflow={handleApproveWorkflow}
        />
      )}
      {activePage === "disasters" && (
        <DisasterMonitor incidents={incidents} onRefresh={refreshAll} />
      )}
      {activePage === "requests" && (
        <SupplyRequestsPage requests={requests} incidents={incidents} onRefresh={refreshAll} />
      )}
      {activePage === "warehouses" && (
        <WarehousesPage warehouses={warehouses} onRefresh={refreshAll} />
      )}
      {activePage === "fleet" && (
        <FleetPage
          vehicles={vehicles}
          warehouses={warehouses}
          deliveries={deliveries}
          onRefresh={refreshAll}
        />
      )}
      {activePage === "routes" && (
        <RoutePlannerPage
          incidents={incidents}
          warehouses={warehouses}
          vehicles={vehicles}
          deliveries={deliveries}
          roadConditions={roadConditions}
          onRefresh={refreshAll}
        />
      )}
      {activePage === "deliveries" && (
        <DeliveriesPage
          deliveries={deliveries}
          warehouses={warehouses}
          vehicles={vehicles}
          roadConditions={roadConditions}
          onRefresh={refreshAll}
        />
      )}
      {activePage === "models" && (
        <AIModelControlPage
          modelsStatus={modelsStatus}
          agentsStatus={agentsStatus}
          agentActivity={agentActivity}
          onRefresh={refreshAll}
        />
      )}
      {activePage === "network" && (
        <PartnersAndAboutPage
          partners={partners}
          onRefresh={refreshAll}
          onNavigate={setActivePage}
        />
      )}
      <LoginModal open={loginOpen} onClose={() => setLoginOpen(false)} />
    </Layout>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <RescueSwarmApp />
    </AuthProvider>
  );
}
