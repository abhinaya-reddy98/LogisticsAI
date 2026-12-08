import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../auth";
import { Field } from "../components/ui";
import { AuthShell } from "./Login";

export default function Register() {
  const { register } = useAuth();
  const nav = useNavigate();
  const [f, setF] = useState({ full_name: "", email: "", password: "", confirm: "" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  const submit = async (e) => {
    e.preventDefault(); setError("");
    if (f.full_name.trim().length < 2) return setError("Enter your full name.");
    if (f.password.length < 8 || !/[A-Za-z]/.test(f.password) || !/\d/.test(f.password))
      return setError("Password needs at least 8 characters, including a letter and a number.");
    if (f.password !== f.confirm) return setError("Passwords do not match.");
    setBusy(true);
    try { await register({ full_name: f.full_name.trim(), email: f.email.trim(), password: f.password }); nav("/"); }
    catch (err) { setError(err.message); } finally { setBusy(false); }
  };

  return (
    <AuthShell title="Create your account" subtitle="Start tracking shipments in minutes"
      footer={<>Already registered? <Link to="/login">Log in</Link></>}>
      <form onSubmit={submit} noValidate>
        <Field label="Full name"><input value={f.full_name} onChange={set("full_name")} autoComplete="name" /></Field>
        <Field label="Email"><input type="email" value={f.email} onChange={set("email")} autoComplete="email" /></Field>
        <Field label="Password" hint="8+ characters with a letter and a number"><input type="password" value={f.password} onChange={set("password")} autoComplete="new-password" /></Field>
        <Field label="Confirm password"><input type="password" value={f.confirm} onChange={set("confirm")} autoComplete="new-password" /></Field>
        {error && <div className="error-box" role="alert">{error}</div>}
        <button className="btn btn-primary btn-block" disabled={busy}>{busy ? "Creating…" : "Create account"}</button>
      </form>
    </AuthShell>
  );
}
