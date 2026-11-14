"use client";

import { AnomalyReport } from "@/features/anomalies/report";
import { useState, type FormEvent } from "react";
import { z } from "zod";
import { Empty, Feedback, Pagination, Panel } from "@/components/common";
import { useSession } from "@/components/session";
import { Button } from "@/components/ui/button";
import { VitalsChart } from "@/components/vitals-chart";
import { EventHistory, PrescriptionHistory, VitalHistory } from "@/features/patients/history";
import { useApi } from "@/hooks/use-api";
import { api, errorMessage } from "@/lib/api";
import type { ClinicalEvent, Page, Prescription, Vital } from "@/types/clinical";

export const sections = {
  vitals: "Sinais vitais", prescriptions: "Prescrições", movements: "Movimentação",
};
export type Section = keyof typeof sections;
const instant = z.string().refine((value) => Number.isFinite(Date.parse(value)), "Informe data e hora válidas.")
  .transform((value) => new Date(value).toISOString());
const vitals = z.object({
  timestamp: instant, heart_rate: z.coerce.number().int().min(1).max(300),
  systolic: z.coerce.number().int().min(1).max(350),
  diastolic: z.coerce.number().int().min(1).max(300), spo2: z.coerce.number().int().min(1).max(100),
}).refine(({ systolic, diastolic }) => systolic > diastolic, "A pressão sistólica deve ser maior que a diastólica.");
const prescriptions = z.object({
  medication: z.string().trim().min(1).max(120), dose: z.string().trim().min(1).max(80),
  frequency: z.string().trim().min(1).max(80), start_date: z.iso.date(),
  end_date: z.union([z.iso.date(), z.literal("")]).transform((value) => value || null),
}).refine(({ start_date, end_date }) => !end_date || end_date >= start_date, "A data final deve ser igual ou posterior à inicial.");
const movements = z.object({ timestamp: instant, description: z.string().trim().min(1).max(500) });

export function Records({ section, patient }: { section: Section; patient: string }) {
  const { key } = useSession();
  const [revision, setRevision] = useState<Prescription | null>(null);
  const [offset, setOffset] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const base = `/patients/${patient}/${section}`;
  const paging = `limit=20&offset=${offset}`;
  const vital = useApi<Page<Vital>>(section === "vitals" ? base + "?" + paging : null);
  const prescription = useApi<Page<Prescription>>(section === "prescriptions" ? base + "?" + paging : null);
  const movement = useApi<Page<ClinicalEvent>>(section === "movements"
    ? `/events?patient_id=${patient}&modality=movement&manual=true&${paging}` : null);
  const history = { vitals: vital, prescriptions: prescription, movements: movement }[section];
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const result = { vitals, prescriptions, movements }[section].safeParse(Object.fromEntries(new FormData(form)));
    if (!result.success) { setError(result.error.issues[0]?.message ?? "Verifique os campos."); return; }
    setBusy(true); setError("");
    try {
      const data = section === "prescriptions" ? { ...result.data, suspended: new FormData(form).has("suspended") } : result.data;
      await api(revision ? base + "/" + revision.id : base, key, { method: revision ? "PUT" : "POST", body: JSON.stringify(data) });
      setRevision(null);
      setOffset(0); history.refresh(); form.reset();
    } catch (error) { setError(errorMessage(error)); }
    finally { setBusy(false); }
  }
  return <div className="stack">
    <Panel title={`Registrar · ${sections[section]}`}>
      <form key={revision?.id ?? "new"} className="stack" onSubmit={submit}>
        <div className="form-grid">
          {section !== "prescriptions" && <label>Data e hora<input name="timestamp" type="datetime-local" required /></label>}
          {section === "vitals" && <>
            <label>Frequência cardíaca (bpm)<input type="number" min="1" max="300" name="heart_rate" required /></label>
            <label>Pressão sistólica (mmHg)<input type="number" min="1" max="350" name="systolic" required /></label>
            <label>Pressão diastólica (mmHg)<input type="number" min="1" max="300" name="diastolic" required /></label>
            <label>Saturação de oxigênio (%)<input type="number" min="1" max="100" name="spo2" required /></label>
          </>}
          {section === "prescriptions" && <>
            <label>Medicamento fictício<input name="medication" defaultValue={revision?.medication} required maxLength={120} /></label>
            <label>Dosagem fictícia<input name="dose" defaultValue={revision?.dose} required maxLength={80} /></label>
            <label>Frequência fictícia<input name="frequency" defaultValue={revision?.frequency} required maxLength={80} /></label>
            <label>Início<input name="start_date" type="date" defaultValue={revision?.start_date} required /></label>
            <label className="checkbox"><input type="checkbox" name="suspended" defaultChecked={revision?.suspended} /> Suspensa</label>
            <label>Término<input name="end_date" type="date" defaultValue={revision?.end_date ?? ""} /></label>
          </>}
          {section === "movements" && <label>Descrição fictícia<textarea name="description" required maxLength={500} rows={2} /></label>}
        </div>
        <Feedback error={error} />
        <div><Button disabled={busy}>{busy ? "Registrando…" : revision ? "Salvar revisão" : "Registrar dados sintéticos"}</Button> {revision && <Button type="button" variant="outline" onClick={() => setRevision(null)}>Cancelar revisão</Button>}</div>
      </form>
    </Panel>
    {vital.data && <Panel title="Evolução no período exibido"><VitalsChart points={[...vital.data.items].reverse()
      .map((row) => ({ ...row, date: row.timestamp }))} /></Panel>}
    <Panel title={`Histórico · ${sections[section]}`}>
      <Feedback {...history} />
      {vital.data && <VitalHistory rows={vital.data.items} />}
      {prescription.data && <><PrescriptionHistory rows={prescription.data.items} />{prescription.data.items.map((row) => <Button className="mr-2 mt-2" key={row.id} variant="outline" onClick={() => setRevision(row)}>Revisar {row.medication}</Button>)}</>}
      {movement.data && <EventHistory rows={movement.data.items} />}
      {history.data && <Pagination {...history.data} change={setOffset} />}
    </Panel>
    <AnomalyReport patient={patient} section={section} vitals={vital.data?.items ?? []} />
    {prescription.data && <CountChart title="Prescrições por início" empty="Nenhuma prescrição no período."
      dates={prescription.data.items.map((row) => row.start_date)} />}
    {movement.data && <CountChart title="Movimentações por dia" empty="Nenhuma movimentação no período."
      dates={movement.data.items.map((row) => row.timestamp.slice(0, 10))} />}
  </div>;
}

function CountChart({ title, empty, dates }: { title: string; empty: string; dates: string[] }) {
  const counts = new Map<string, number>();
  for (const date of dates) counts.set(date, (counts.get(date) ?? 0) + 1);
  const largest = Math.max(1, ...counts.values());
  return <Panel title={title} description="Registros da página atual · dias em UTC">
    {dates.length ? <ul className="grid gap-2">{[...counts.entries()].sort().map(([date, count]) =>
      <li key={date} className="grid grid-cols-[6rem_1fr_2rem] items-center gap-2">
        <time dateTime={date}>{date.split("-").reverse().join("/")}</time>
        <div className="h-3 rounded bg-slate-100"><div className="h-full rounded bg-[#087889]" style={{ width: `${count / largest * 100}%` }} /></div>
        <strong>{count}</strong>
      </li>)}</ul> : <Empty>{empty}</Empty>}
  </Panel>;
}
