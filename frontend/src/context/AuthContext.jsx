import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { apiRequest, getStoredToken, setStoredToken } from "../api/client";

const AuthContext = createContext(null);

export const ROLE_LABELS = {
  ADMIN: "Administrator",
  EMERGENCY_COORDINATOR: "Emergency Coordinator",
  WAREHOUSE_MANAGER: "Warehouse Manager",
  FLEET_MANAGER: "Fleet Manager",
  RELIEF_PARTNER: "Relief Partner",
};

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  const loadMe = useCallback(async () => {
    const token = getStoredToken();
    if (token) {
      try {
        const me = await apiRequest("/api/auth/me");
        setUser(me);
        setLoading(false);
        return;
      } catch {
        setStoredToken(null);
      }
    }
    // In DEMO_MODE, auto-provision Emergency Coordinator session via server demo-login endpoint (zero hardcoded passwords)
    try {
      const demo = await apiRequest("/api/auth/demo-login/EMERGENCY_COORDINATOR", {
        method: "POST",
      });
      setStoredToken(demo.access_token);
      setUser(demo.user);
    } catch {
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadMe();
  }, [loadMe]);

  const login = async (username, password) => {
    const res = await apiRequest("/api/auth/login", {
      method: "POST",
      body: { username, password },
    });
    setStoredToken(res.access_token);
    setUser(res.user);
    return res.user;
  };

  const switchDemoRole = async (roleName) => {
    const res = await apiRequest(`/api/auth/demo-login/${roleName}`, {
      method: "POST",
    });
    setStoredToken(res.access_token);
    setUser(res.user);
    return res.user;
  };

  const logout = () => {
    setStoredToken(null);
    setUser(null);
  };

  const hasRole = (...allowed) => {
    if (!user) return false;
    if (user.role === "ADMIN") return true;
    return allowed.includes(user.role);
  };

  return (
    <AuthContext.Provider value={{ user, loading, login, switchDemoRole, logout, hasRole }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}
