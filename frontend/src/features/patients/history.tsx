import { Badge, Empty, modalityLabels } from "@/components/common";
import { date, dateTime } from "@/lib/utils";
import type { ClinicalEvent, Prescription, Vital } from "@/types/clinical";

export function VitalHistory({ rows }: { rows: Vital[] }) {
  if (!rows.length) return <Empty>Nenhum sinal vital registrado.</Empty>;
  return <div className="table-wrap"><table>
    <thead><tr><th>Registro</th><th>FC (bpm)</th><th>PA (mmHg)</th><th>SpO₂ (%)</th></tr></thead>
    <tbody>{rows.map((row) => <tr key={row.id}>
      <td>{dateTime(row.timestamp)}</td><td>{row.heart_rate}</td><td>{row.systolic}/{row.diastolic}</td><td>{row.spo2}</td>
    </tr>)}</tbody>
  </table></div>;
}

export function PrescriptionHistory({ rows }: { rows: Prescription[] }) {
  if (!rows.length) return <Empty>Nenhuma prescrição registrada.</Empty>;
  return <ul className="activity-list">{rows.map((row) => <li key={row.id}><div>
    <strong>{row.medication}</strong><small>{row.dose} · {row.frequency}</small>
    <small className="block">{date(row.start_date)}{row.end_date ? ` a ${date(row.end_date)}` : " · Sem data de término"}</small>
    {row.suspended && <p className="muted">Suspensa</p>}
    {row.changes.length > 0 && <details><summary>Histórico de alterações</summary>
      <ol className="activity-list">{row.changes.map((item, index) => {
        const before = item.before as Record<string, unknown> | null;
        const after = item.after as Record<string, unknown> | undefined;
        const fields = { medication: "Medicamento", dose: "Dose", frequency: "Frequência",
          start_date: "Início", end_date: "Término", suspended: "Suspensa" };
        const display = (value: unknown) => value === null ? "—" : typeof value === "boolean" ? (value ? "Sim" : "Não") : String(value);
        return <li key={index}><div>
          <strong>Versão {String(item.version ?? index + 1)}</strong>
          {typeof item.at === "string" && <small>{dateTime(item.at)}</small>}
          {after ? <ul>{Object.entries(fields).filter(([key]) => !before || before[key] !== after[key]).map(([key, label]) =>
            <li key={key}>{label} · {before ? display(before[key]) + " → " : ""}{display(after[key])}</li>)}</ul>
            : <pre className="evidence">{JSON.stringify(item, null, 2)}</pre>}
        </div></li>;
      })}</ol>
    </details>}
  </div></li>)}</ul>;
}

export function EventHistory({ rows }: { rows: ClinicalEvent[] }) {
  if (!rows.length) return <Empty>Nenhum evento registrado.</Empty>;
  return <ul className="activity-list">{rows.map((event) => <li key={event.id}>
    <div className="min-w-0"><strong>{event.event_type}</strong>
      <small>{dateTime(event.timestamp)} · {modalityLabels[event.modality]}{event.source === "demo" ? " · Sintético" : ""}</small>
      {typeof event.evidence.description === "string" && <p className="mt-1 break-words">{event.evidence.description}</p>}
    </div><span className="pushed"><Badge value={event.severity} /></span>
  </li>)}</ul>;
}
