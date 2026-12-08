import { useState } from "react";
import { AlertCircle, Bot, Cpu, Info, Sparkles } from "lucide-react";
import { api } from "../api";
import { RISK_META, fmtDateTime } from "../utils";
import { useToast } from "./Toast";
import { ErrorBox, RiskBadge } from "./ui";

export default function AIPanel({ shipment, analysis, onDone }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const toast = useToast();
  const delivered = shipment.status === "delivered";

  const run = async () => {
    setBusy(true); setError("");
    try {
      const a = await api.analyze(shipment.id);
      toast(a.source === "gemini" ? "Gemini analysis complete" : "Analysis complete (rule-based fallback)", a.source === "gemini" ? "success" : "warn");
      onDone();
    } catch (e) { setError(e.message); } finally { setBusy(false); }
  };
  const isAI = analysis?.source === "gemini";

  return (
    <section className="card">
      <div className="card-head">
        <h3><Sparkles size={18} /> AI disruption analysis</h3>
        {!delivered && <button className="btn btn-primary" onClick={run} disabled={busy}>
          {busy ? "Analyzing…" : analysis ? "Re-analyze" : "Analyze shipment"}</button>}
      </div>
      <p className="notice"><Info size={15} /> Predictions are estimates, not carrier-confirmed facts. They never change the shipment's actual status.</p>
      {error && <ErrorBox message={error} />}
      {delivered && <p className="muted">This shipment is delivered, so no disruption analysis is needed.</p>}
      {!analysis && !delivered && !busy && <p className="muted">No analysis yet. Click “Analyze shipment” to check this shipment for delays and risks.</p>}
      {analysis && (
        <div className="analysis">
          <div className="analysis-top">
            <div className="score" style={{ "--c": RISK_META[analysis.risk_level].color }}>
              <strong>{analysis.risk_score}</strong><small>/ 100</small>
            </div>
            <div className="analysis-meta">
              <div className="row gap"><RiskBadge level={analysis.risk_level} source={isAI ? "gemini" : "rules"} />
                <span className={`source-tag ${isAI ? "ai" : "fb"}`}>{isAI ? <Bot size={13} /> : <Cpu size={13} />}
                  {isAI ? `Gemini · ${analysis.model}` : "Rule-based fallback"}</span></div>
              <div className="muted small">Predicted delay: <strong>{analysis.predicted_delay_days} day(s)</strong> · Confidence: {analysis.confidence} · {fmtDateTime(analysis.created_at)}</div>
            </div>
          </div>
          {!isAI && analysis.fallback_reason && <p className="notice warn"><AlertCircle size={15} /> Gemini was not used: {analysis.fallback_reason}</p>}
          <p className="summary">{analysis.summary}</p>
          <h4>Risk factors</h4>
          <ul className="factors">{analysis.risk_factors.map((f, i) => (
            <li key={i}><span className="sev" style={{ "--c": RISK_META[f.severity].color }}>{f.severity}</span>
              <div><strong>{f.factor}</strong><div className="muted small">{f.detail}</div></div></li>))}</ul>
          <h4>Recommended corrective actions</h4>
          <ol className="recs">{analysis.recommendations.map((r, i) => (
            <li key={i}><span className="sev" style={{ "--c": RISK_META[r.priority].color }}>{r.priority}</span>
              <div><strong>{r.action}</strong><div className="muted small">{r.rationale}</div></div></li>))}</ol>
        </div>
      )}
    </section>
  );
}
