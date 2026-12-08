import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { ArrowLeft, MapPin, Package, Pencil, Trash2 } from "lucide-react";
import { api } from "../api";
import AIPanel from "../components/AIPanel";
import ShipmentForm from "../components/ShipmentForm";
import Timeline from "../components/Timeline";
import { useToast } from "../components/Toast";
import { ErrorBox, Field, Modal, ProgressBar, RiskBadge, Spinner, StatusBadge } from "../components/ui";
import { STATUS_OPTIONS, etaText, fmtDate } from "../utils";

const STEPS = ["pending", "in_transit", "out_for_delivery", "delivered"];
const STEP_LABEL = { pending: "Booked", in_transit: "In transit", out_for_delivery: "Out for delivery", delivered: "Delivered" };

function Stepper({ status, previousHint }) {
  // 'delayed' is shown on the in-transit step
  const idx = status === "delayed" ? 1 : STEPS.indexOf(status);
  return (
    <ol className="stepper">{STEPS.map((s, i) => (
      <li key={s} className={`${i <= idx ? "done" : ""} ${i === idx ? "current" : ""} ${status === "delayed" && i === idx ? "delayed" : ""}`}>
        <span className="step-dot" /><span>{status === "delayed" && i === idx ? "Delayed" : STEP_LABEL[s]}</span></li>))}</ol>
  );
}

export default function ShipmentDetail() {
  const { id } = useParams();
  const nav = useNavigate();
  const toast = useToast();
  const [s, setS] = useState(null);
  const [error, setError] = useState("");
  const [modal, setModal] = useState(null);
  const [upd, setUpd] = useState({ status: "in_transit", location: "", description: "", progress: "" });
  const [updBusy, setUpdBusy] = useState(false);
  const [updError, setUpdError] = useState("");

  const load = useCallback(() => {
    setError("");
    api.getShipment(id).then((d) => { setS(d); setUpd((u) => ({ ...u, status: d.status })); }).catch((e) => setError(e.message));
  }, [id]);
  useEffect(() => { setS(null); load(); }, [load]);

  if (error) return <div className="page"><Link to="/shipments" className="back"><ArrowLeft size={16} /> Shipments</Link><ErrorBox message={error} onRetry={load} /></div>;
  if (!s) return <Spinner label="Loading shipment…" />;

  const submitStatus = async (e) => {
    e.preventDefault(); setUpdError("");
    if (upd.progress !== "" && !(Number(upd.progress) >= 0 && Number(upd.progress) <= 100)) return setUpdError("Progress must be 0–100.");
    setUpdBusy(true);
    try {
      const body = { status: upd.status };
      if (upd.location.trim()) body.location = upd.location.trim();
      if (upd.description.trim()) body.description = upd.description.trim();
      if (upd.progress !== "") body.progress_percent = Number(upd.progress);
      setS(await api.updateStatus(s.id, body));
      setUpd({ ...upd, location: "", description: "", progress: "" });
      toast("Status update recorded");
    } catch (err) { setUpdError(err.message); } finally { setUpdBusy(false); }
  };
  const doEdit = async (payload) => {
    const { progress_percent, ...rest } = payload;
    setS(await api.updateShipment(s.id, { ...rest, ...(progress_percent !== null ? { progress_percent } : {}) }));
    toast("Shipment updated"); setModal(null);
  };
  const doDelete = async () => {
    try { await api.deleteShipment(s.id); toast("Shipment deleted"); nav("/shipments"); }
    catch (err) { toast(err.message, "error"); }
  };

  return (
    <div className="page">
      <Link to="/shipments" className="back"><ArrowLeft size={16} /> Shipments</Link>
      <div className="page-head">
        <div>
          <h1 className="mono">{s.tracking_id}</h1>
          <p className="muted">{s.cargo_description} · {s.carrier}</p>
        </div>
        <div className="row gap">
          <button className="btn" onClick={() => setModal("edit")}><Pencil size={16} /> Edit</button>
          <button className="btn btn-danger-outline" onClick={() => setModal("delete")}><Trash2 size={16} /> Delete</button>
        </div>
      </div>

      <section className="card hero">
        <div className="route">
          <div><small className="muted">Origin</small><strong>{s.origin}</strong></div>
          <div className="route-line"><ProgressBar value={s.progress_percent} status={s.status} /><span className="small muted">{s.progress_percent}% complete</span></div>
          <div className="right"><small className="muted">Destination</small><strong>{s.destination}</strong></div>
        </div>
        <Stepper status={s.status} />
        <div className="facts">
          <div><small>Status <span className="tag">carrier-confirmed</span></small><StatusBadge status={s.status} /></div>
          <div><small>Predicted risk <span className="tag pred">{s.risk_source === "gemini" ? "AI prediction" : "rules prediction"}</span></small>
            {s.status === "delivered" ? <span className="muted">–</span> : <RiskBadge level={s.risk_level} source={s.risk_source} />}</div>
          <div><small>Current location</small><span><MapPin size={14} /> {s.current_location}</span></div>
          <div><small>Estimated delivery</small><span>{fmtDate(s.estimated_delivery)} · <em>{etaText(s)}</em></span></div>
          <div><small>Ship date</small><span>{fmtDate(s.ship_date)}</span></div>
          <div><small>Weight</small><span><Package size={14} /> {s.weight_kg ? `${s.weight_kg.toLocaleString()} kg` : "–"}</span></div>
        </div>
      </section>

      <div className="grid-detail">
        <AIPanel shipment={s} analysis={s.latest_analysis} onDone={load} />
        <div className="stack">
          <section className="card">
            <h3>Record status update</h3>
            <form onSubmit={submitStatus} className="form-stack" noValidate>
              <Field label="New status"><select value={upd.status} onChange={(e) => setUpd({ ...upd, status: e.target.value })}>{STATUS_OPTIONS.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}</select></Field>
              <Field label="Current location"><input value={upd.location} onChange={(e) => setUpd({ ...upd, location: e.target.value })} placeholder={s.current_location} /></Field>
              <Field label="Progress (%)" hint="Optional"><input type="number" min="0" max="100" value={upd.progress} onChange={(e) => setUpd({ ...upd, progress: e.target.value })} /></Field>
              <Field label="Note"><input value={upd.description} onChange={(e) => setUpd({ ...upd, description: e.target.value })} placeholder="e.g. Cleared customs" maxLength={500} /></Field>
              {updError && <div className="error-box">{updError}</div>}
              <button className="btn btn-primary" disabled={updBusy}>{updBusy ? "Saving…" : "Add update"}</button>
            </form>
          </section>
          <section className="card"><h3>Tracking history</h3><Timeline events={s.events} /></section>
        </div>
      </div>

      {modal === "edit" && <Modal title={`Edit ${s.tracking_id}`} onClose={() => setModal(null)} wide>
        <ShipmentForm initial={s} onSubmit={doEdit} onCancel={() => setModal(null)} submitLabel="Save changes" /></Modal>}
      {modal === "delete" && <Modal title="Delete shipment?" onClose={() => setModal(null)}>
        <p>This permanently deletes <strong>{s.tracking_id}</strong> with its tracking history and AI analyses.</p>
        <div className="form-actions"><button className="btn" onClick={() => setModal(null)}>Cancel</button>
          <button className="btn btn-danger" onClick={doDelete}>Delete</button></div></Modal>}
    </div>
  );
}
