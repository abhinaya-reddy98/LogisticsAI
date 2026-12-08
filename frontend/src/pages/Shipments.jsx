import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { ArrowDown, ArrowUp, ChevronLeft, ChevronRight, Pencil, Plus, Search, Trash2 } from "lucide-react";
import { api } from "../api";
import ShipmentForm from "../components/ShipmentForm";
import { useToast } from "../components/Toast";
import { Empty, ErrorBox, Modal, ProgressBar, RiskBadge, Spinner, StatusBadge } from "../components/ui";
import { STATUS_OPTIONS, etaText, fmtDate } from "../utils";

const COLUMNS = [
  { key: "tracking_id", label: "Tracking ID", sort: "tracking_id" },
  { key: "route", label: "Route" },
  { key: "carrier", label: "Carrier", sort: "carrier" },
  { key: "status", label: "Status", sort: "status" },
  { key: "risk", label: "Predicted risk", sort: "risk" },
  { key: "progress", label: "Progress", sort: "progress" },
  { key: "eta", label: "ETA", sort: "estimated_delivery" },
  { key: "actions", label: "" },
];

export default function Shipments() {
  const [sp, setSp] = useSearchParams();
  const q = {
    search: sp.get("search") || "", status: sp.get("status") || "", risk: sp.get("risk") || "",
    carrier: sp.get("carrier") || "", sort_by: sp.get("sort_by") || "created_at",
    order: sp.get("order") || "desc", page: Number(sp.get("page") || 1),
  };
  const [searchText, setSearchText] = useState(q.search);
  const [data, setData] = useState(null);
  const [carriers, setCarriers] = useState([]);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [modal, setModal] = useState(null); // {type:'create'|'edit'|'delete', shipment}
  const [busy, setBusy] = useState(false);
  const toast = useToast();
  const reqId = useRef(0);

  const update = (patch) => {
    const next = { ...q, ...patch };
    const params = {};
    Object.entries(next).forEach(([k, v]) => { if (v && !(k === "page" && v === 1) && !(k === "sort_by" && v === "created_at") && !(k === "order" && v === "desc")) params[k] = v; });
    setSp(params);
  };

  const load = useCallback(() => {
    const id = ++reqId.current;
    setLoading(true); setError("");
    api.listShipments({ search: q.search, status: q.status, risk: q.risk, carrier: q.carrier,
      sort_by: q.sort_by, order: q.order, page: q.page, page_size: 10 })
      .then((d) => { if (id === reqId.current) setData(d); })
      .catch((e) => { if (id === reqId.current) setError(e.message); })
      .finally(() => { if (id === reqId.current) setLoading(false); });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sp]);
  useEffect(load, [load]);
  useEffect(() => { api.carriers().then(setCarriers).catch(() => {}); }, [data?.total]);

  // debounce the search box
  useEffect(() => {
    const t = setTimeout(() => { if (searchText !== q.search) update({ search: searchText, page: 1 }); }, 350);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [searchText]);

  const sortBy = (key) => update({ sort_by: key, order: q.sort_by === key && q.order === "asc" ? "desc" : "asc", page: 1 });

  const doCreate = async (payload) => { const s = await api.createShipment(payload); toast(`Created ${s.tracking_id}`); setModal(null); load(); };
  const doEdit = async (payload) => {
    const { status, progress_percent, ...rest } = payload;
    await api.updateShipment(modal.shipment.id, { ...rest, status, ...(progress_percent !== null ? { progress_percent } : {}) });
    toast("Shipment updated"); setModal(null); load();
  };
  const doDelete = async () => {
    setBusy(true);
    try { await api.deleteShipment(modal.shipment.id); toast("Shipment deleted"); setModal(null); load(); }
    catch (e) { toast(e.message, "error"); } finally { setBusy(false); }
  };

  const filtersActive = q.search || q.status || q.risk || q.carrier;

  return (
    <div className="page">
      <div className="page-head">
        <div><h1>Shipments</h1><p className="muted">Search, filter and manage every shipment.</p></div>
        <button className="btn btn-primary" onClick={() => setModal({ type: "create" })}><Plus size={16} /> New shipment</button>
      </div>

      <div className="card filters">
        <div className="search-box"><Search size={16} />
          <input value={searchText} onChange={(e) => setSearchText(e.target.value)} placeholder="Search ID, city, carrier, cargo…" aria-label="Search shipments" /></div>
        <select value={q.status} onChange={(e) => update({ status: e.target.value, page: 1 })} aria-label="Filter by status">
          <option value="">All statuses</option>{STATUS_OPTIONS.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}</select>
        <select value={q.risk} onChange={(e) => update({ risk: e.target.value, page: 1 })} aria-label="Filter by risk">
          <option value="">Any predicted risk</option><option value="high">High risk</option><option value="medium">Medium risk</option><option value="low">Low risk</option></select>
        <select value={q.carrier} onChange={(e) => update({ carrier: e.target.value, page: 1 })} aria-label="Filter by carrier">
          <option value="">All carriers</option>{carriers.map((c) => <option key={c}>{c}</option>)}</select>
        {filtersActive && <button className="btn" onClick={() => { setSearchText(""); setSp({}); }}>Clear</button>}
      </div>

      <section className="card">
        {error && <ErrorBox message={error} onRetry={load} />}
        {!data && loading && <Spinner label="Loading shipments…" />}
        {data && (data.items.length === 0 ? <Empty title="No shipments found" hint={filtersActive ? "Try clearing filters." : "Create your first shipment."} /> : (
          <div className={`table-wrap ${loading ? "dim" : ""}`}><table className="table">
            <thead><tr>{COLUMNS.map((c) => (
              <th key={c.key} className={c.sort ? "sortable" : ""} onClick={c.sort ? () => sortBy(c.sort) : undefined}>
                {c.label}{c.sort === q.sort_by && (q.order === "asc" ? <ArrowUp size={13} /> : <ArrowDown size={13} />)}</th>))}</tr></thead>
            <tbody>{data.items.map((s) => (
              <tr key={s.id}>
                <td><Link className="link mono" to={`/shipments/${s.id}`}>{s.tracking_id}</Link><div className="muted small cargo">{s.cargo_description}</div></td>
                <td>{s.origin}<div className="muted small">→ {s.destination}</div></td>
                <td>{s.carrier}</td>
                <td><StatusBadge status={s.status} /></td>
                <td>{s.status === "delivered" ? <span className="muted">–</span> : <RiskBadge level={s.risk_level} source={s.risk_source} />}</td>
                <td className="w-progress"><ProgressBar value={s.progress_percent} status={s.status} /><span className="small muted">{s.progress_percent}%</span></td>
                <td className="nowrap">{fmtDate(s.estimated_delivery)}<div className="muted small">{etaText(s)}</div></td>
                <td className="nowrap">
                  <button className="icon-btn" title="Edit" aria-label={`Edit ${s.tracking_id}`} onClick={() => setModal({ type: "edit", shipment: s })}><Pencil size={16} /></button>
                  <button className="icon-btn danger" title="Delete" aria-label={`Delete ${s.tracking_id}`} onClick={() => setModal({ type: "delete", shipment: s })}><Trash2 size={16} /></button></td>
              </tr>))}</tbody></table></div>))}
        {data && data.total > 0 && (
          <div className="pager"><span className="muted small">{data.total} shipment{data.total === 1 ? "" : "s"} · page {data.page} of {data.pages}</span>
            <div><button className="btn btn-sm" disabled={data.page <= 1} onClick={() => update({ page: data.page - 1 })}><ChevronLeft size={14} /> Prev</button>
              <button className="btn btn-sm" disabled={data.page >= data.pages} onClick={() => update({ page: data.page + 1 })}>Next <ChevronRight size={14} /></button></div></div>)}
      </section>

      {modal?.type === "create" && <Modal title="New shipment" onClose={() => setModal(null)} wide>
        <ShipmentForm onSubmit={doCreate} onCancel={() => setModal(null)} submitLabel="Create shipment" /></Modal>}
      {modal?.type === "edit" && <Modal title={`Edit ${modal.shipment.tracking_id}`} onClose={() => setModal(null)} wide>
        <ShipmentForm initial={modal.shipment} onSubmit={doEdit} onCancel={() => setModal(null)} submitLabel="Save changes" /></Modal>}
      {modal?.type === "delete" && <Modal title="Delete shipment?" onClose={() => setModal(null)}>
        <p>This permanently deletes <strong>{modal.shipment.tracking_id}</strong> with its tracking history and AI analyses.</p>
        <div className="form-actions"><button className="btn" onClick={() => setModal(null)}>Cancel</button>
          <button className="btn btn-danger" onClick={doDelete} disabled={busy}>{busy ? "Deleting…" : "Delete"}</button></div></Modal>}
    </div>
  );
}
