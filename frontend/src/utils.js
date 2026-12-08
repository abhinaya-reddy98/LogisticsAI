export const STATUS_META = {
  pending:          { label: "Pending",          color: "#64748b" },
  in_transit:       { label: "In transit",       color: "#2563eb" },
  out_for_delivery: { label: "Out for delivery", color: "#7c3aed" },
  delivered:        { label: "Delivered",        color: "#16a34a" },
  delayed:          { label: "Delayed",          color: "#dc2626" },
};
export const STATUS_OPTIONS = Object.entries(STATUS_META).map(([value, m]) => ({ value, label: m.label }));
export const RISK_META = {
  low:    { label: "Low risk",    color: "#16a34a" },
  medium: { label: "Medium risk", color: "#d97706" },
  high:   { label: "High risk",   color: "#dc2626" },
};

const dateFmt = new Intl.DateTimeFormat("en-GB", { day: "2-digit", month: "short", year: "numeric" });
const dateTimeFmt = new Intl.DateTimeFormat("en-GB", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" });

export const fmtDate = (d) => (d ? dateFmt.format(new Date(d + (d.length === 10 ? "T00:00:00" : ""))) : "–");
export const fmtDateTime = (d) => (d ? dateTimeFmt.format(new Date(d)) : "–");
export const todayISO = () => new Date().toISOString().slice(0, 10);

export function daysUntil(isoDate) {
  const a = new Date(isoDate + "T00:00:00");
  const b = new Date(); b.setHours(0, 0, 0, 0);
  return Math.round((a - b) / 86400000);
}
export function etaText(s) {
  if (s.status === "delivered") return "Delivered";
  const d = daysUntil(s.estimated_delivery);
  if (d === 0) return "Due today";
  return d > 0 ? `${d} day${d === 1 ? "" : "s"} left` : `${-d} day${d === -1 ? "" : "s"} overdue`;
}
