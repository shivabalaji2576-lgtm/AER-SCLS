import React from "react";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import StatusBadge from "../components/StatusBadge";
import AgentSwarmPage from "../pages/AgentSwarmPage";
import CommandDashboard from "../pages/CommandDashboard";
import SimulationLabPage from "../pages/SimulationLabPage";
import Layout from "../components/Layout";
import { AuthProvider } from "../context/AuthContext";

describe("AER-SCLS Frontend Critical Workflows", () => {
  it("renders semantic StatusBadge labels accurately", () => {
    render(<StatusBadge value="Critical" />);
    expect(screen.getByText("Critical")).toBeInTheDocument();
  });

  it("allows unread notifications to be opened with a keyboard-accessible button", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: false,
        status: 503,
        json: async () => ({ detail: "Authentication unavailable" }),
      })
    );
    const onMarkRead = vi.fn();

    try {
      render(
        <AuthProvider>
          <Layout
            activePage="dashboard"
            onNavigate={vi.fn()}
            notifications={{
              unread_count: 1,
              items: [{ id: 17, title: "Flood alert", message: "New incident", severity: "High" }],
            }}
            onMarkRead={onMarkRead}
          >
            <div>Dashboard</div>
          </Layout>
        </AuthProvider>
      );
      await act(async () => {
        await new Promise((resolve) => setTimeout(resolve, 0));
      });

      fireEvent.click(screen.getByRole("button", { name: /Notifications \(1 unread\)/i }));
      fireEvent.click(screen.getByRole("button", { name: /Flood alert/i }));
      expect(onMarkRead).toHaveBeenCalledWith(17);
    } finally {
      vi.unstubAllGlobals();
    }
  });

  it("renders Emergency Command Center KPIs and Human Approval queue from live summary data", () => {
    const onApprove = vi.fn();
    const summary = {
      active_model: { provider: "ollama", model_name: "qwen2.5:7b" },
      kpis: {
        total_active_disasters: 2,
        critical_incidents: 1,
        available_warehouses: 4,
        total_affected_locations: 4,
        total_people_affected: 1350,
        active_emergency_requests: 3,
        available_vehicles: 6,
        vehicles_in_transit: 2,
        available_warehouse_supplies: 55000,
        critical_supply_shortages: 0,
        pending_deliveries: 3,
        delayed_or_disrupted_deliveries: 1,
        completed_deliveries: 1,
        active_ai_agents: 8,
      },
      charts: {
        incidents_by_severity: [],
        supply_distribution: [],
        vehicle_utilization: [],
        delivery_completion: { completion_pct: 25, breakdown: [] },
        warehouse_inventory: [],
        demand_vs_availability: [],
        response_timeline: [],
      },
      activity_feed: [],
      pending_approvals: [
        {
          workflow_run_id: 42,
          run_code: "RUN-TEST42",
          incident_id: 2,
          explanation: "Staged 3 flood relief orders for approval.",
        },
      ],
    };

    render(
      <CommandDashboard
        summary={summary}
        loading={false}
        error=""
        onNavigate={vi.fn()}
        onApproveWorkflow={onApprove}
        approvingRunId={null}
      />
    );

    expect(screen.getByText("AER-SCLS Emergency Command Center")).toBeInTheDocument();
    expect(screen.getByText("1,350")).toBeInTheDocument();
    const approveBtn = screen.getByRole("button", { name: /Approve & Dispatch/i });
    fireEvent.click(approveBtn);
    expect(onApprove).toHaveBeenCalledWith(42);
  });

  it("renders visual 8-agent LangGraph pipeline and inspects execution inputs/outputs", () => {
    const agents = [
      { agent_name: "Disaster Detection Agent", last_status: "Success", total_runs: 2, last_latency_ms: 4 },
      { agent_name: "Demand Prediction Agent", last_status: "Success", total_runs: 2, last_latency_ms: 3 },
    ];
    const activity = [
      {
        id: 101,
        agent_name: "Demand Prediction Agent",
        status: "Success",
        execution_mode: "deterministic_fallback",
        model_used: "deterministic-rules-v1",
        latency_ms: 3,
        summary: "Calculated 3-day relief baseline",
        reasoning: "Deterministic per-capita heuristics",
        input_summary: { request_count: 3 },
        output_json: { assumptions: { planning_horizon_days: 3 } },
        created_at: "2026-12-09T10:00:00Z",
      },
    ];
    render(<AgentSwarmPage agentsStatus={agents} agentActivity={activity} workflows={[]} />);
    expect(screen.getByText(/Central LangGraph Swarm Pipeline/i)).toBeInTheDocument();
    expect(screen.getByText("Human Approval Gate")).toBeInTheDocument();
    expect(screen.getAllByText(/Calculated 3-day relief baseline/i).length).toBeGreaterThanOrEqual(2);
    expect(screen.getByText(/planning_horizon_days/i)).toBeInTheDocument();
  });

  it("triggers flood simulation API call and displays agent execution trace", async () => {
    const mockFetch = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({
        simulation: "flood",
        workflow: {
          workflow_run_id: 77,
          status: "Awaiting Approval",
          explanation: "8 agents completed flood staging.",
          state: {
            execution_trace: [
              {
                agent_name: "Disaster Detection Agent",
                execution_mode: "deterministic_fallback",
                latency_ms: 5,
                summary: "Detected Flood at Godavari",
              },
            ],
          },
        },
      }),
    });
    vi.stubGlobal("fetch", mockFetch);

    const onRefresh = vi.fn().mockResolvedValue(undefined);
    render(
      <SimulationLabPage
        simEvents={[]}
        simPaused={false}
        onRefresh={onRefresh}
        onNavigate={vi.fn()}
        onApproveWorkflow={vi.fn()}
      />
    );

    fireEvent.click(screen.getByRole("button", { name: /1\. Simulate Flood/i }));
    await waitFor(() => {
      expect(screen.getByText(/Detected Flood at Godavari/i)).toBeInTheDocument();
    });
    expect(mockFetch).toHaveBeenCalledWith(
      "/api/simulation/flood",
      expect.objectContaining({ method: "POST" })
    );
    vi.unstubAllGlobals();
  });
});
