"use client";

import { useState } from "react";
import { Feedback } from "@/components/common";
import { useApi } from "@/hooks/use-api";
import type { Page, Patient } from "@/types/clinical";

export function PatientSelect({ value, onChange, empty = "Selecione um paciente", search = true }: {
  value: string; onChange: (value: string) => void; empty?: string; search?: boolean;
}) {
  const [query, setQuery] = useState("");
  const result = useApi<Page<Patient>>("/patients?" + new URLSearchParams({ q: query, limit: "100" }));
  const selected = useApi<{ patient: Patient }>(value && !result.data?.items.some((row) => row.id === value)
    ? `/patients/${value}` : null);
  return <div className="grid gap-2">
    {search && <input type="search" aria-label="Buscar paciente por nome ou prontuário" placeholder="Buscar por nome ou prontuário"
      value={query} onChange={(event) => setQuery(event.target.value)} />}
    <select aria-label="Paciente" value={value} onChange={(event) => onChange(event.target.value)}>
      <option value="">{empty}</option>
      {value && !result.data?.items.some((row) => row.id === value) &&
        <option value={value}>{selected.data?.patient.name ?? "Paciente selecionado"}</option>}
      {result.data?.items.map((row) => <option key={row.id} value={row.id}>{row.name} · {row.record_code}</option>)}
    </select>
    <Feedback {...result} />
    <Feedback {...selected} />
  </div>;
}
