// Thin fetch wrapper around the FastAPI backend.
const BASE = (import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000/api").replace(/\/$/, "");
const TOKEN_KEY = "logisticsai_token";

export const tokenStore = {
  get: () => { try { return localStorage.getItem(TOKEN_KEY); } catch { return null; } },
  set: (t) => { try { localStorage.setItem(TOKEN_KEY, t); } catch { /* ignore */ } },
  clear: () => { try { localStorage.removeItem(TOKEN_KEY); } catch { /* ignore */ } },
};

let onUnauthorized = () => {};
export const setUnauthorizedHandler = (fn) => { onUnauthorized = fn; };

export class ApiError extends Error {
  constructor(message, status) { super(message); this.status = status; }
}

function messageFrom(data, status) {
  const d = data?.detail;
  if (typeof d === "string") return d;
  if (Array.isArray(d)) {   // FastAPI validation errors
    return d.map((e) => `${(e.loc || []).slice(1).join(".") || "field"}: ${e.msg.replace(/^Value error, /, "")}`).join("; ");
  }
  return `Request failed (HTTP ${status}).`;
}

async function request(method, path, { body, params, auth = true } = {}) {
  const url = new URL(BASE + path, window.location.origin);
  Object.entries(params || {}).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== "") url.searchParams.set(k, v);
  });
  const headers = {};
  if (body !== undefined) headers["Content-Type"] = "application/json";
  const token = tokenStore.get();
  if (auth && token) headers.Authorization = `Bearer ${token}`;

  let res;
  try {
    res = await fetch(url, { method, headers, body: body !== undefined ? JSON.stringify(body) : undefined });
  } catch {
    throw new ApiError("Cannot reach the server. Is the backend running on " + BASE + " ?", 0);
  }
  if (res.status === 204) return null;
  let data = null;
  try { data = await res.json(); } catch { /* non-JSON body */ }
  if (!res.ok) {
    if (res.status === 401 && auth) onUnauthorized();
    throw new ApiError(messageFrom(data, res.status), res.status);
  }
  return data;
}

export const api = {
  login: (email, password) => request("POST", "/auth/login", { body: { email, password }, auth: false }),
  register: (payload) => request("POST", "/auth/register", { body: payload, auth: false }),
  me: () => request("GET", "/auth/me"),
  dashboard: () => request("GET", "/dashboard/summary"),
  listShipments: (params) => request("GET", "/shipments", { params }),
  carriers: () => request("GET", "/shipments/carriers"),
  getShipment: (id) => request("GET", `/shipments/${id}`),
  byTracking: (tid) => request("GET", `/shipments/by-tracking/${encodeURIComponent(tid)}`),
  createShipment: (body) => request("POST", "/shipments", { body }),
  updateShipment: (id, body) => request("PUT", `/shipments/${id}`, { body }),
  updateStatus: (id, body) => request("POST", `/shipments/${id}/status`, { body }),
  deleteShipment: (id) => request("DELETE", `/shipments/${id}`),
  analyze: (id) => request("POST", `/shipments/${id}/analyze`),
  analyses: (id) => request("GET", `/shipments/${id}/analyses`, { params: { limit: 5 } }),
  aiStatus: () => request("GET", "/ai/status"),
  scan: (limit = 5) => request("POST", "/ai/scan", { params: { limit } }),
};
