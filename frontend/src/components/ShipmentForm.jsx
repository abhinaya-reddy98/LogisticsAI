import { useState } from "react";
import { Field } from "./ui";
import { STATUS_OPTIONS, todayISO } from "../utils";

const EMPTY = { cargo_description: "", carrier: "", origin: "", destination: "", current_location: "",
  weight_kg: "", ship_date: todayISO(), estimated_delivery: "", status: "pending", progress_percent: "" };

export default function ShipmentForm({ initial, onSubmit, onCancel, submitLabel }) {
  const [f, setF] = useState(initial ? {
    ...EMPTY, ...initial, weight_kg: initial.weight_kg ?? "", progress_percent: initial.progress_percent ?? "" } : EMPTY);
  const [errors, setErrors] = useState({});
  const [busy, setBusy] = useState(false);
  const [serverError, setServerError] = useState("");
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  const validate = () => {
    const e = {};
    ["cargo_description", "carrier", "origin", "destination"].forEach((k) => {
      if (f[k].trim().length < 2) e[k] = "Required (min 2 characters)";
    });
    if (!f.estimated_delivery) e.estimated_delivery = "Required";
    if (f.ship_date && f.estimated_delivery && f.estimated_delivery < f.ship_date) e.estimated_delivery = "Cannot be before ship date";
    if (f.weight_kg !== "" && !(Number(f.weight_kg) > 0)) e.weight_kg = "Must be greater than 0";
    if (f.progress_percent !== "" && !(Number(f.progress_percent) >= 0 && Number(f.progress_percent) <= 100)) e.progress_percent = "0 – 100";
    return e;
  };

  const submit = async (ev) => {
    ev.preventDefault();
    const e = validate(); setErrors(e); setServerError("");
    if (Object.keys(e).length) return;
    const payload = {
      cargo_description: f.cargo_description.trim(), carrier: f.carrier.trim(),
      origin: f.origin.trim(), destination: f.destination.trim(),
      ship_date: f.ship_date || null, estimated_delivery: f.estimated_delivery, status: f.status,
      weight_kg: f.weight_kg === "" ? null : Number(f.weight_kg),
      progress_percent: f.progress_percent === "" ? null : Number(f.progress_percent),
    };
    if (f.current_location.trim()) payload.current_location = f.current_location.trim();
    setBusy(true);
    try { await onSubmit(payload); } catch (err) { setServerError(err.message); } finally { setBusy(false); }
  };

  return (
    <form onSubmit={submit} noValidate className="form-grid">
      <Field label="Cargo description *" error={errors.cargo_description}><input value={f.cargo_description} onChange={set("cargo_description")} maxLength={255} /></Field>
      <Field label="Carrier *" error={errors.carrier}><input value={f.carrier} onChange={set("carrier")} maxLength={100} placeholder="e.g. Maersk" /></Field>
      <Field label="Origin *" error={errors.origin}><input value={f.origin} onChange={set("origin")} placeholder="City, Country" /></Field>
      <Field label="Destination *" error={errors.destination}><input value={f.destination} onChange={set("destination")} placeholder="City, Country" /></Field>
      <Field label="Current location" hint="Defaults to origin" error={errors.current_location}><input value={f.current_location} onChange={set("current_location")} /></Field>
      <Field label="Weight (kg)" error={errors.weight_kg}><input type="number" min="0" step="any" value={f.weight_kg} onChange={set("weight_kg")} /></Field>
      <Field label="Ship date"><input type="date" value={f.ship_date} onChange={set("ship_date")} /></Field>
      <Field label="Estimated delivery *" error={errors.estimated_delivery}><input type="date" value={f.estimated_delivery} onChange={set("estimated_delivery")} /></Field>
      <Field label="Status"><select value={f.status} onChange={set("status")}>{STATUS_OPTIONS.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}</select></Field>
      <Field label="Progress (%)" hint="Leave blank for automatic" error={errors.progress_percent}><input type="number" min="0" max="100" value={f.progress_percent} onChange={set("progress_percent")} /></Field>
      {serverError && <div className="error-box form-wide" role="alert">{serverError}</div>}
      <div className="form-actions form-wide">
        <button type="button" className="btn" onClick={onCancel}>Cancel</button>
        <button className="btn btn-primary" disabled={busy}>{busy ? "Saving…" : submitLabel}</button>
      </div>
    </form>
  );
}
