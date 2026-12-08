import { useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { LayoutDashboard, LogOut, Menu, Package, Search, Truck } from "lucide-react";
import { api } from "../api";
import { useAuth } from "../auth";
import { useToast } from "./Toast";

export default function Layout() {
  const { user, logout } = useAuth();
  const nav = useNavigate();
  const toast = useToast();
  const [open, setOpen] = useState(false);
  const [tid, setTid] = useState("");

  const track = async (e) => {
    e.preventDefault();
    if (!tid.trim()) return;
    try {
      const s = await api.byTracking(tid.trim());
      setTid(""); nav(`/shipments/${s.id}`);
    } catch (err) { toast(err.message, "error"); }
  };
  const link = ({ isActive }) => (isActive ? "nav-link active" : "nav-link");

  return (
    <div className="shell">
      <aside className={`sidebar ${open ? "open" : ""}`} onClick={() => setOpen(false)}>
        <div className="brand"><span className="brand-logo"><Truck size={18} /></span> LogisticsAI</div>
        <nav>
          <NavLink to="/" end className={link}><LayoutDashboard size={18} /> Dashboard</NavLink>
          <NavLink to="/shipments" className={link}><Package size={18} /> Shipments</NavLink>
        </nav>
        <div className="sidebar-foot">
          <div className="legend"><span className="badge" style={{ "--c": "#2563eb" }}>Status</span> carrier-confirmed</div>
          <div className="legend"><span className="badge badge-pred" style={{ "--c": "#d97706" }}>Risk</span> AI / rules prediction</div>
        </div>
      </aside>
      <div className="main">
        <header className="topbar">
          <button className="icon-btn menu-btn" onClick={() => setOpen((o) => !o)} aria-label="Menu"><Menu size={20} /></button>
          <form className="track-box" onSubmit={track}>
            <Search size={16} />
            <input value={tid} onChange={(e) => setTid(e.target.value)} placeholder="Track by ID, e.g. LAI-7KQ29XMD4" aria-label="Tracking ID" />
          </form>
          <div className="user">
            <span className="avatar">{user.full_name.slice(0, 1).toUpperCase()}</span>
            <span className="user-name">{user.full_name}</span>
            <button className="icon-btn" onClick={logout} title="Log out" aria-label="Log out"><LogOut size={18} /></button>
          </div>
        </header>
        <main className="content"><Outlet /></main>
      </div>
    </div>
  );
}
