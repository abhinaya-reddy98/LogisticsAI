import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Truck } from "lucide-react";
import { useAuth } from "../auth";
import { Field } from "../components/ui";

export function AuthShell({ title, subtitle, children, footer }) {
  return (
    <div className="auth-page">
      <div className="auth-side">
        <div className="brand big"><span className="brand-logo"><Truck size={22} /></span> LogisticsAI</div>
        <h2>See disruptions before your customers do.</h2>
        <p>Track every shipment, spot delays and at-risk deliveries early, and get AI-generated corrective actions.</p>
      </div>
      <div className="auth-card">
        <h1>{title}</h1><p className="muted">{subtitle}</p>
        {children}<p className="auth-foot">{footer}</p>
      </div>
    </div>
  );
}

export default function Login() {
  const { login } = useAuth();
  const nav = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const submit = async (e) => {
    e.preventDefault(); setError("");
    if (!email.trim() || !password) return setError("Enter your email and password.");
    setBusy(true);
    try { await login(email.trim(), password); nav("/"); }
    catch (err) { setError(err.message); } finally { setBusy(false); }
  };

  return (
    <AuthShell title="Welcome back" subtitle="Log in to your logistics workspace"
      footer={<>New here? <Link to="/register">Create an account</Link></>}>
      <form onSubmit={submit} noValidate>
        <Field label="Email"><input type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="you@company.com" /></Field>
        <Field label="Password"><input type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} /></Field>
        {error && <div className="error-box" role="alert">{error}</div>}
        <button className="btn btn-primary btn-block" disabled={busy}>{busy ? "Signing in…" : "Log in"}</button>
      </form>
      <button type="button" className="demo-fill" onClick={() => { setEmail("demo@logisticsai.com"); setPassword("Demo@12345"); }}>
        Use demo account (demo@logisticsai.com)
      </button>
    </AuthShell>
  );
}
