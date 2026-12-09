import React, { useEffect, useState } from "react";
import { Shield, X } from "lucide-react";
import { ROLE_LABELS, useAuth } from "../context/AuthContext";

export default function LoginModal({ open, onClose }) {
  const { user, login, switchDemoRole } = useAuth();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!open) return;
    const onKeyDown = (e) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [open, onClose]);

  if (!open) return null;

  const handleSubmit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      await login(username, password);
      onClose();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const handleDemoPick = async (roleKey) => {
    setBusy(true);
    setError("");
    try {
      await switchDemoRole(roleKey);
      onClose();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 bg-black/70 backdrop-blur-sm flex items-center justify-center p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="login-modal-title"
    >
      <div className="cmd-card w-full max-w-md p-6 border-amber-500/40 space-y-4">
        <div className="flex items-center justify-between">
          <h2 id="login-modal-title" className="text-lg font-bold text-white flex items-center gap-2">
            <Shield className="w-5 h-5 text-amber-400" /> Role Authentication
          </h2>
          <button
            type="button"
            onClick={onClose}
            className="text-slate-300 hover:text-white p-1 rounded"
            aria-label="Close authentication modal"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {user && (
          <div className="p-2.5 rounded-xl bg-slate-900 border border-slate-700 text-xs text-slate-200">
            Signed in as <strong className="text-amber-300">{user.full_name}</strong> ({user.role})
          </div>
        )}

        {error && (
          <div role="alert" className="text-xs text-red-400">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-3">
          <div>
            <label htmlFor="login-username" className="text-xs text-slate-300">
              Username
            </label>
            <input
              id="login-username"
              required
              className="cmd-input mt-1"
              placeholder="e.g., coordinator"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
            />
          </div>
          <div>
            <label htmlFor="login-password" className="text-xs text-slate-300">
              Password
            </label>
            <input
              id="login-password"
              required
              type="password"
              className="cmd-input mt-1"
              placeholder="Enter account password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </div>
          <button type="submit" disabled={busy} className="cmd-btn-primary w-full">
            Sign In with Credentials
          </button>
        </form>

        <div className="pt-3 border-t border-slate-800 space-y-2">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-amber-300">
            DEMO MODE Quick Role Access
          </div>
          <div className="grid grid-cols-2 gap-2">
            {Object.entries(ROLE_LABELS).map(([k, lbl]) => (
              <button
                key={k}
                type="button"
                disabled={busy}
                onClick={() => handleDemoPick(k)}
                className="cmd-btn-secondary !py-1.5 text-xs"
              >
                {lbl}
              </button>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
