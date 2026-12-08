import { STATUS_META, fmtDateTime } from "../utils";

export default function Timeline({ events }) {
  if (!events.length) return <p className="muted">No tracking events yet.</p>;
  return (
    <ol className="timeline">
      {events.map((e, i) => (
        <li key={e.id} className={i === 0 ? "latest" : ""}>
          <span className="dot" style={{ background: (STATUS_META[e.status] || {}).color }} />
          <div>
            <div className="tl-title">{e.description}</div>
            <div className="tl-meta">{e.location} · {fmtDateTime(e.event_time)} · {(STATUS_META[e.status] || {}).label}</div>
          </div>
        </li>
      ))}
    </ol>
  );
}
