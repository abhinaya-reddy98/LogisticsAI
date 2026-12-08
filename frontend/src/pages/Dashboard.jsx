import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { AlertTriangle, CheckCircle2, Clock, Package, ShieldAlert, Sparkles, Truck } from "lucide-react";
import { Bar, BarChart, CartesianGrid, Cell, Legend, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api } from "../api";
import { useToast } from "../components/Toast";
import { Empty, ErrorBox, ProgressBar, RiskBadge, Spinner, StatCard, StatusBadge } from "../components/ui";
import { RISK_META, STATUS_META, etaText, fmtDate } from "../utils";

function ShipmentRow({ s }) {
  return (
    <tr>
      <td><Link className="link mono" to={`/shipments/${s.id}`}>{s.tracking_id}</Link></td>
      <td>{s.origin} → {s.destination}</td>
      <td><StatusBadge status={s.status} /></td>
      <td><RiskBadge level={s.risk_level} source={s.risk_source} /></td>
      <td className="nowrap">{fmtDate(s.estimated_delivery)}<div className="muted small">{etaText(s)}</div></td>
    </tr>
  );
}

export default function Dashboard() {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [scanning, setScanning] = useState(false);
  const toast = useToast();
  const nav = useNavigate();

  const load = useCallback(() => {
    setError("");
    api.dashboard().then(setData).catch((e) => setError(e.message));
  }, []);
  useEffect(load, [load]);

  const scan = async () => {
    setScanning(true);
    try {
      const r = await api.scan(5);
      toast(r.gemini_count === r.analyzed && r.analyzed
        ? `Gemini analyzed ${r.analyzed} shipments`
        : `Analyzed ${r.analyzed} shipments (${r.fallback_count} with rule-based fallback)`,
        r.fallback_count ? "warn" : "success");
      load();
    } catch (e) { toast(e.message, "error"); } finally { setScanning(false); }
  };

  if (error) return <ErrorBox message={error} onRetry={load} />;
  if (!data) return <Spinner label="Loading dashboard…" />;
  const { counts: c } = data;
  const go = (q) => () => nav("/shipments" + q);

  return (
    <div className="page">
      <div className="page-head">
        <div><h1>Dashboard</h1><p className="muted">Live overview of your shipments and predicted disruptions.</p></div>
        <button className="btn btn-primary" onClick={scan} disabled={scanning || c.total === 0}>
          <Sparkles size={16} /> {scanning ? "Scanning…" : "AI scan top 5 risks"}</button>
      </div>

      <div className="stats">
        <StatCard icon={Package} label="Total shipments" value={c.total} tone="#0f172a" onClick={go("")} />
        <StatCard icon={CheckCircle2} label="Delivered" value={c.delivered} tone={STATUS_META.delivered.color} onClick={go("?status=delivered")} />
        <StatCard icon={Truck} label="In transit" value={c.in_transit} tone={STATUS_META.in_transit.color} onClick={go("?status=in_transit")} />
        <StatCard icon={Clock} label="Delayed" value={c.delayed} tone={STATUS_META.delayed.color} onClick={go("?status=delayed")} />
        <StatCard icon={ShieldAlert} label="At risk (predicted)" value={c.at_risk} tone="#d97706" onClick={go("?risk=medium")} />
      </div>

      <div className="grid-3">
        <section className="card">
          <h3>Shipments by status</h3>
          <div className="chart"><ResponsiveContainer>
            <PieChart>
              <Pie data={data.status_breakdown.filter((s) => s.value > 0)} dataKey="value" nameKey="name" innerRadius={55} outerRadius={85} paddingAngle={2}>
                {data.status_breakdown.filter((s) => s.value > 0).map((s) => <Cell key={s.name} fill={STATUS_META[s.name].color} />)}
              </Pie>
              <Tooltip formatter={(v, n) => [v, STATUS_META[n]?.label || n]} />
              <Legend formatter={(n) => STATUS_META[n]?.label || n} />
            </PieChart></ResponsiveContainer></div>
        </section>
        <section className="card">
          <h3>Active shipments by predicted risk</h3>
          <div className="chart"><ResponsiveContainer>
            <BarChart data={data.risk_breakdown.map((r) => ({ ...r, label: RISK_META[r.name].label }))}>
              <CartesianGrid strokeDasharray="3 3" vertical={false} />
              <XAxis dataKey="label" /><YAxis allowDecimals={false} /><Tooltip />
              <Bar dataKey="value" name="Shipments" radius={[6, 6, 0, 0]}>
                {data.risk_breakdown.map((r) => <Cell key={r.name} fill={RISK_META[r.name].color} />)}
              </Bar></BarChart></ResponsiveContainer></div>
        </section>
        <section className="card">
          <h3>Upcoming deliveries (14 days)</h3>
          <div className="chart"><ResponsiveContainer>
            <BarChart data={data.upcoming_deliveries.map((d) => ({ ...d, label: d.date.slice(5) }))}>
              <CartesianGrid strokeDasharray="3 3" vertical={false} />
              <XAxis dataKey="label" interval={1} tick={{ fontSize: 11 }} /><YAxis allowDecimals={false} /><Tooltip />
              <Bar dataKey="count" name="Deliveries due" fill="#2563eb" radius={[4, 4, 0, 0]} /></BarChart></ResponsiveContainer></div>
        </section>
      </div>

      <div className="grid-2">
        <section className="card">
          <div className="card-head"><h3><AlertTriangle size={18} /> Needs attention</h3><Link className="link" to="/shipments?risk=medium">View all</Link></div>
          {data.attention.length === 0 ? <Empty title="Nothing needs attention" hint="No delayed or at-risk shipments." /> : (
            <div className="table-wrap"><table className="table"><tbody>{data.attention.map((s) => (
              <tr key={s.id}>
                <td><Link className="link mono" to={`/shipments/${s.id}`}>{s.tracking_id}</Link><div className="muted small">{s.carrier}</div></td>
                <td>{s.origin} → {s.destination}</td>
                <td><StatusBadge status={s.status} /></td>
                <td><RiskBadge level={s.risk_level} source={s.risk_source} /></td>
              </tr>))}</tbody></table></div>)}
        </section>
        <section className="card">
          <h3>Carrier performance</h3>
          <div className="chart tall"><ResponsiveContainer>
            <BarChart data={data.carriers} layout="vertical" margin={{ left: 16 }} barSize={8} barGap={2}>
              <CartesianGrid strokeDasharray="3 3" horizontal={false} />
              <XAxis type="number" allowDecimals={false} /><YAxis type="category" dataKey="carrier" width={96} tick={{ fontSize: 12 }} />
              <Tooltip /><Legend />
              <Bar dataKey="total" name="Total" fill="#94a3b8" radius={[0, 4, 4, 0]} />
              <Bar dataKey="delayed" name="Delayed" fill={STATUS_META.delayed.color} radius={[0, 4, 4, 0]} />
              <Bar dataKey="at_risk" name="At risk" fill="#d97706" radius={[0, 4, 4, 0]} /></BarChart></ResponsiveContainer></div>
        </section>
      </div>

      <section className="card">
        <div className="card-head"><h3>Recently updated</h3><Link className="link" to="/shipments">All shipments</Link></div>
        {data.recent.length === 0 ? <Empty title="No shipments yet" hint="Create your first shipment from the Shipments page." /> : (
          <div className="table-wrap"><table className="table">
            <thead><tr><th>Tracking ID</th><th>Route</th><th>Status</th><th>Predicted risk</th><th>ETA</th></tr></thead>
            <tbody>{data.recent.map((s) => <ShipmentRow key={s.id} s={s} />)}</tbody></table></div>)}
      </section>
    </div>
  );
}
