import { AlertTriangle, Loader2, X } from "lucide-react";
import { RISK_META, STATUS_META } from "../utils";

export function Spinner({ label = "Loading…" }) {
  return <div className="state"><Loader2 className="spin" size={22} /> <span>{label}</span></div>;
}

export function ErrorBox({ message, onRetry }) {
  return (
    <div className="error-box" role="alert">
      <AlertTriangle size={18} /> <span>{message}</span>
      {onRetry && <button className="btn btn-sm" onClick={onRetry}>Retry</button>}
    </div>
  );
}

export function Empty({ title, hint }) {
  return <div className="state empty"><strong>{title}</strong>{hint && <span>{hint}</span>}</div>;
}

/** Carrier-confirmed status. */
export function StatusBadge({ status }) {
  const m = STATUS_META[status] || { label: status, color: "#64748b" };
  return <span className="badge" style={{ "--c": m.color }}>{m.label}</span>;
}

/** AI / rules PREDICTION – visually distinct (dashed) from carrier status. */
export function RiskBadge({ level, source }) {
  const m = RISK_META[level] || RISK_META.low;
  const tip = source === "gemini" ? "Predicted by Gemini AI" : "Predicted by rule-based engine";
  return <span className="badge badge-pred" style={{ "--c": m.color }} title={tip}>{m.label}</span>;
}

export function ProgressBar({ value, status }) {
  const color = (STATUS_META[status] || {}).color || "#2563eb";
  return (
    <div className="progress" role="progressbar" aria-valuenow={value} aria-valuemin={0} aria-valuemax={100}>
      <div className="progress-fill" style={{ width: `${value}%`, background: color }} />
    </div>
  );
}

export function StatCard({ icon: Icon, label, value, tone, onClick }) {
  return (
    <button className="stat" style={{ "--c": tone }} onClick={onClick}>
      <span className="stat-icon"><Icon size={20} /></span>
      <span className="stat-body"><span className="stat-value">{value}</span><span className="stat-label">{label}</span></span>
    </button>
  );
}

export function Modal({ title, onClose, children, wide }) {
  return (
    <div className="overlay" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className={`modal ${wide ? "modal-wide" : ""}`} role="dialog" aria-modal="true" aria-label={title}>
        <div className="modal-head"><h3>{title}</h3>
          <button className="icon-btn" onClick={onClose} aria-label="Close"><X size={18} /></button></div>
        {children}
      </div>
    </div>
  );
}

export function Field({ label, error, children, hint }) {
  return (
    <label className="field"><span>{label}</span>{children}
      {hint && <small>{hint}</small>}{error && <small className="field-error">{error}</small>}</label>
  );
}
