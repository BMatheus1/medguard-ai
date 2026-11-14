"use client";

import { Suspense, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { ChevronRight, Plus } from "lucide-react";
import { Avatar, Badge, Empty, Feedback, Heading, Pagination, Panel } from "@/components/common";
import { Button } from "@/components/ui/button";
import { PatientForm } from "@/features/patients/form";
import { useApi } from "@/hooks/use-api";
import { date } from "@/lib/utils";
import type { Page, Patient } from "@/types/clinical";

function Patients() {
  const router = useRouter();
  const params = useSearchParams();
  const [creating, setCreating] = useState(params.get("novo") === "1");
  const [q, setQ] = useState("");
  const [monitoring, setMonitoring] = useState(params.get("monitoring") ?? "");
  const [offset, setOffset] = useState(0);
  const query = new URLSearchParams({ q, offset: String(offset), limit: "12" });
  if (monitoring) query.set("monitoring", monitoring);
  const result = useApi<Page<Patient>>("/patients?" + query);
  return <div className="stack">
    <Heading title="Pacientes" description="Consulte e gerencie prontuários fictícios."
      action={<Button onClick={() => setCreating(true)}><Plus size={17} /> Novo paciente</Button>} />
    {creating && <Panel title="Cadastrar paciente"><PatientForm cancel={() => setCreating(false)}
      onSaved={(patient) => router.push(`/pacientes/${patient.id}`)} /></Panel>}
    <Panel title="Cadastro de pacientes">
      <div className="toolbar">
        <input type="search" aria-label="Buscar pacientes" value={q} placeholder="Buscar por nome ou prontuário"
          onChange={(event) => { setQ(event.target.value); setOffset(0); }} />
        <select aria-label="Filtrar monitoramento" value={monitoring}
          onChange={(event) => { setMonitoring(event.target.value); setOffset(0); }}>
          <option value="">Todos os estados</option><option value="true">Em monitoramento</option>
          <option value="false">Fora de monitoramento</option>
        </select>
      </div>
      <Feedback {...result} />
      {result.data && (result.data.items.length ? <div className="table-wrap">
        <table><thead><tr><th>Paciente</th><th>Prontuário</th><th>Cadastro</th><th>Monitoramento</th><th><span className="sr-only">Detalhes</span></th></tr></thead>
          <tbody>{result.data.items.map((patient) => <tr key={patient.id}>
            <td><Link className="table-person" href={`/pacientes/${patient.id}`}><Avatar name={patient.name} />{patient.name}</Link></td>
            <td>{patient.record_code}</td><td>{date(patient.created_at)}</td>
            <td><Badge value={patient.monitoring ? "monitoring" : "inactive"}>{patient.monitoring ? "Ativo" : "Inativo"}</Badge></td>
            <td><Button asChild variant="ghost"><Link href={`/pacientes/${patient.id}`} aria-label={`Ver ${patient.name}`}><ChevronRight size={18} /></Link></Button></td>
          </tr>)}</tbody>
        </table>
      </div> : <Empty>Nenhum paciente encontrado.</Empty>)}
      {result.data && <Pagination {...result.data} change={setOffset} />}
    </Panel>
  </div>;
}

export default function Page() {
  return <Suspense fallback={<Feedback loading />}><Patients /></Suspense>;
}
