import React, { useState } from "react";
import { apiRequest } from "../api/client";
import StatusBadge from "../components/StatusBadge";

const CAROUSEL_SLIDES = [
  {
    img: "https://res.cloudinary.com/dtlgnsawx/image/upload/v1763977684/shutterstock_753807385-2560x852_sly43y.jpg",
    title: "One Autonomous Network for Every Relief Route",
    subtitle: "Connecting relief organizations, warehouses, fleets, and emergency coordinators in one system.",
  },
  {
    img: "https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcTKfYzcrHyDe4Ep1foDoKrZ3e0tQVnXFBB4Dw&s",
    title: "Real-Time Multi-Agent Coordination",
    subtitle: "8 specialized LangGraph AI agents reduce disaster response bottlenecks.",
  },
  {
    img: "https://img.freepik.com/free-photo/semi-truck-port-sunset_23-2151998731.jpg?semt=ais_hybrid&w=740&q=80",
    title: "Smarter Emergency Fleet Utilization",
    subtitle: "Optimize capacity, avoid blocked corridors, and reassign broken vehicles instantaneously.",
  },
];

const FOUNDERS = [
  {
    name: "VANAPARTHY AGASTHYA SRIRAM",
    role: "CEO · Chief Executive Officer",
    img: "https://res.cloudinary.com/dtlgnsawx/image/upload/v1763803448/WhatsApp_Image_2025-11-22_at_2.53.34_PM_mmdzwl.jpg",
  },
  {
    name: "SRI MEHAR KARTHIK",
    role: "CSEO · Chief Supply Chain Executive Officer",
    img: "https://res.cloudinary.com/dtlgnsawx/image/upload/v1763802725/WhatsApp_Image_2025-11-22_at_2.37.56_PM_jgrjbw.jpg",
  },
  {
    name: "SHIVA BALAJI",
    role: "CFO · Chief Financial Officer",
    img: "https://res.cloudinary.com/dtlgnsawx/image/upload/v1763802955/Gemini_Generated_Image_4lrx634lrx634lrx_zezhpx.png",
  },
  {
    name: "S KARTHIKEYAN",
    role: "COO · Chief Operating Officer",
    img: "https://res.cloudinary.com/dtlgnsawx/image/upload/v1763803097/WhatsApp_Image_2025-11-22_at_2.37.32_PM_d0zxol.jpg",
  },
  {
    name: "SAMA BHUVAN REDDY",
    role: "Founder",
    img: "https://res.cloudinary.com/dtlgnsawx/image/upload/v1763804586/WhatsApp_Image_2025-11-22_at_3.03.41_PM_zz0epl.jpg",
  },
];

export default function PartnersAndAboutPage({ partners = [], onRefresh, onNavigate }) {
  const [tab, setTab] = useState("home");
  const [slideIdx, setSlideIdx] = useState(0);
  const [submitting, setSubmitting] = useState(false);
  const [msg, setMsg] = useState("");
  const [form, setForm] = useState({
    partner_name: "",
    partner_type: "Relief Organization",
    contact_person: "",
    contact_email: "",
    contact_phone: "",
    primary_location: "",
    services_covered: "",
    notes: "",
  });

  const handleSubmitPartner = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    setMsg("");
    try {
      await apiRequest("/api/partners", { method: "POST", body: form });
      setForm({
        partner_name: "",
        partner_type: "Relief Organization",
        contact_person: "",
        contact_email: "",
        contact_phone: "",
        primary_location: "",
        services_covered: "",
        notes: "",
      });
      setMsg("Relief partner saved to AER-SCLS database.");
      await onRefresh();
    } catch (err) {
      setMsg(err.message);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Section Tabs preserving original NextGen Navigation */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-white">
            Emergency Response Network &amp; Relief Partner Portal
          </h1>
          <p className="text-xs text-slate-400">
            Coordinate relief organizations, emergency vehicle providers, warehouse partners, and rescue teams.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          {[
            ["home", "Home Overview"],
            ["whyus", "Why Us?"],
            ["ideology", "Ideology"],
            ["partners", "Relief Partners"],
            ["founders", "Founders"],
          ].map(([id, label]) => (
            <button
              key={id}
              type="button"
              onClick={() => setTab(id)}
              className={tab === id ? "cmd-btn-primary !py-1.5 text-xs" : "cmd-btn-secondary !py-1.5 text-xs"}
            >
              {label}
            </button>
          ))}
        </div>
      </div>

      {tab === "home" && (
        <div className="space-y-6">
          {/* Hero Carousel */}
          <div className="relative rounded-2xl overflow-hidden border border-slate-800 shadow-2xl">
            <img
              src={CAROUSEL_SLIDES[slideIdx].img}
              alt={CAROUSEL_SLIDES[slideIdx].title}
              className="w-full h-72 sm:h-96 object-cover brightness-75"
            />
            <div className="absolute inset-0 bg-gradient-to-t from-[#020617] via-transparent to-transparent flex flex-col justify-end p-6 sm:p-10">
              <h2 className="text-2xl sm:text-3xl font-bold text-white drop-shadow">
                {CAROUSEL_SLIDES[slideIdx].title}
              </h2>
              <p className="text-sm sm:text-base text-slate-200 max-w-2xl mt-1">
                {CAROUSEL_SLIDES[slideIdx].subtitle}
              </p>
              <div className="flex gap-2 mt-4">
                {CAROUSEL_SLIDES.map((_, idx) => (
                  <button
                    key={idx}
                    type="button"
                    onClick={() => setSlideIdx(idx)}
                    className={`h-2 rounded-full transition-all ${
                      slideIdx === idx ? "w-8 bg-amber-400" : "w-3 bg-slate-500"
                    }`}
                  />
                ))}
              </div>
            </div>
          </div>

          {/* Transformed Feature Cards */}
          <div className="text-center">
            <h2 className="text-xl font-bold text-white">Emergency Command &amp; Control Center</h2>
            <p className="text-xs text-slate-400">Stay connected, informed, and autonomous during crises.</p>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
            <div className="feature-card p-6 space-y-3">
              <div className="feature-icon-wrapper">
                <i className="bi bi-people-fill feature-icon" />
              </div>
              <h3 className="text-lg font-semibold text-white">Emergency Response Network</h3>
              <p className="text-xs text-slate-300">
                Connecting relief organizations, warehouses, vehicle providers, and rescue coordinators.
              </p>
              <button type="button" onClick={() => setTab("whyus")} className="hero-btn">
                View More
              </button>
            </div>
            <div className="feature-card p-6 space-y-3">
              <div className="feature-icon-wrapper">
                <i className="bi bi-lightbulb-fill feature-icon" />
              </div>
              <h3 className="text-lg font-semibold text-white">Autonomous Ideology</h3>
              <p className="text-xs text-slate-300">
                Built on multi-agent swarm intelligence, deterministic safety, and human oversight.
              </p>
              <button type="button" onClick={() => setTab("ideology")} className="hero-btn">
                View More
              </button>
            </div>
            <div className="feature-card p-6 space-y-3">
              <div className="feature-icon-wrapper">
                <i className="bi bi-speedometer2 feature-icon" />
              </div>
              <h3 className="text-lg font-semibold text-white">Coordinator Command Hub</h3>
              <p className="text-xs text-slate-300">
                Live telemetry, flood simulations, and AI dispatch staging prevent delivery delays.
              </p>
              <button type="button" onClick={() => onNavigate("dashboard")} className="hero-btn">
                Open Command Center
              </button>
            </div>
          </div>
        </div>
      )}

      {tab === "whyus" && (
        <div className="detail-card p-6 space-y-4">
          <img
            src="https://www.mganalyser.com/images/whyus.jpg"
            alt="Why Us"
            className="w-full h-48 object-cover rounded-xl"
          />
          <h2 className="text-xl font-bold text-center text-white">
            Why Choose AER-SCLS?
          </h2>
          <ul className="custom-list text-sm text-slate-300">
            <li>
              <span className="list-heading">Connect the entire emergency relief chain</span>
              <p>Relief organizations, emergency coordinators, vehicle providers, and warehouses in one system.</p>
            </li>
            <li>
              <span className="list-heading">Zero dispatch confusion</span>
              <p>Real-time vehicle, inventory reservation, and blocked-road updates prevent misallocation.</p>
            </li>
            <li>
              <span className="list-heading">Human-in-the-loop trust &amp; transparency</span>
              <p>Verified profiles and human approval gates govern every critical dispatch decision.</p>
            </li>
            <li>
              <span className="list-heading">Deterministic &amp; open-weight AI reliability</span>
              <p>Works offline with local Ollama models or deterministic optimization — zero paid API lock-in.</p>
            </li>
          </ul>
        </div>
      )}

      {tab === "ideology" && (
        <div className="detail-card p-6 space-y-4">
          <img
            src="https://what-and-how.net/wp-content/uploads/2022/06/What-is-Ideology-logo.jpg"
            alt="Ideology"
            className="w-full h-48 object-cover rounded-xl"
          />
          <h2 className="text-xl font-bold text-center text-white">Our Emergency Coordination Ideology</h2>
          <ul className="custom-list text-sm text-slate-300">
            <li>
              <span className="list-heading">Swarm collaboration saves critical minutes</span>
              <p>Eight specialized agents pass structured JSON state from detection to monitoring.</p>
            </li>
            <li>
              <span className="list-heading">Deterministic math over guesswork</span>
              <p>PuLP/OR-Tools optimization and Dijkstra road routing handle quantities, capacities, and distances.</p>
            </li>
            <li>
              <span className="list-heading">Instant replanning when conditions shift</span>
              <p>Road blockages or vehicle breakdowns trigger immediate route and fleet re-allocation.</p>
            </li>
          </ul>
        </div>
      )}

      {tab === "partners" && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <form onSubmit={handleSubmitPartner} className="detail-card p-6 space-y-3">
            <h2 className="text-lg font-bold text-white">Add Relief Partner</h2>
            <p className="text-xs text-slate-400">
              Onboard a relief organization, transport partner, or warehouse directly into the AER-SCLS database.
            </p>
            {msg && <div className="p-2.5 rounded-lg bg-amber-500/20 text-amber-200 text-xs">{msg}</div>}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <input
                required
                className="cmd-input"
                placeholder="Organization / Partner Name"
                value={form.partner_name}
                onChange={(e) => setForm({ ...form, partner_name: e.target.value })}
              />
              <select
                className="cmd-input"
                value={form.partner_type}
                onChange={(e) => setForm({ ...form, partner_type: e.target.value })}
              >
                <option>Relief Organization</option>
                <option>Emergency Coordinator</option>
                <option>Emergency Vehicle Provider</option>
                <option>Warehouse Partner</option>
                <option>Rescue Team</option>
                <option>Other</option>
              </select>
              <input
                required
                className="cmd-input"
                placeholder="Contact Person"
                value={form.contact_person}
                onChange={(e) => setForm({ ...form, contact_person: e.target.value })}
              />
              <input
                required
                type="email"
                className="cmd-input"
                placeholder="Email"
                value={form.contact_email}
                onChange={(e) => setForm({ ...form, contact_email: e.target.value })}
              />
              <input
                required
                className="cmd-input"
                placeholder="Phone (+91 ...)"
                value={form.contact_phone}
                onChange={(e) => setForm({ ...form, contact_phone: e.target.value })}
              />
              <input
                required
                className="cmd-input"
                placeholder="Primary Location"
                value={form.primary_location}
                onChange={(e) => setForm({ ...form, primary_location: e.target.value })}
              />
            </div>
            <textarea
              rows={2}
              className="cmd-input"
              placeholder="Services / Relief Corridors Covered"
              value={form.services_covered}
              onChange={(e) => setForm({ ...form, services_covered: e.target.value })}
            />
            <textarea
              rows={2}
              className="cmd-input"
              placeholder="Additional Notes"
              value={form.notes}
              onChange={(e) => setForm({ ...form, notes: e.target.value })}
            />
            <button type="submit" disabled={submitting} className="hero-btn">
              <i className="bi bi-plus-circle mr-1" /> {submitting ? "Saving..." : "Submit Partner Request"}
            </button>
          </form>

          <div className="detail-card p-6 space-y-4">
            <h2 className="text-lg font-bold text-white">Active Relief &amp; Logistics Partners ({partners.length})</h2>
            <div className="space-y-2.5 max-h-96 overflow-y-auto">
              {partners.map((p) => (
                <div key={p.id} className="p-3 rounded-xl bg-slate-900/75 border border-slate-800 text-xs">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-bold text-white text-sm">{p.partner_name}</span>
                    <StatusBadge value="info" label={p.partner_type} />
                  </div>
                  <div className="text-slate-400 mt-0.5">
                    {p.contact_person} • {p.primary_location} • {p.contact_phone}
                  </div>
                  {p.services_covered && <div className="text-slate-300 mt-1">{p.services_covered}</div>}
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {tab === "founders" && (
        <div className="space-y-4">
          <h2 className="text-xl font-bold text-center text-white">
            AER-SCLS Platform Founders &amp; Contributors
          </h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {FOUNDERS.map((f) => (
              <div key={f.name} className="founder-card p-5 flex flex-col items-center text-center">
                <img src={f.img} alt={f.name} className="founder-photo mb-3" />
                <h3 className="text-sm font-bold text-white">{f.name}</h3>
                <p className="text-xs text-slate-400 mt-1">{f.role}</p>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
