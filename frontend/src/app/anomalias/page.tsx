"use client";

import { Suspense, useState } from "react";
import { useSearchParams } from "next/navigation";
import { ShieldCheck } from "lucide-react";
import { Empty, Feedback, Heading, Panel } from "@/components/common";
import { Button } from "@/components/ui/button";
import { PatientSelect } from "@/features/patients/select";
import { Records, sections, type Section } from "@/features/anomalies/records";

function Anomalies() {
  const query = useSearchParams();
  const [patient, setPatient] = useState(query.get("patient_id") ?? "");
  const [section, setSection] = useState<Section>(() => {
    const initial = query.get("section");
    return initial === "movements" || initial === "prescriptions" ? initial : "vitals";
  });
  return <div className="stack">
    <Heading title="Anomalias clínicas" description="Registre e consulte sinais vitais, prescrições e movimentações." />
    <p className="notice"><ShieldCheck size={17} /> Registros sintéticos. A detecção automática está desativada.</p>
    <Panel title="Prontuário e modalidade">
      <div className="stack"><PatientSelect value={patient} onChange={setPatient} />
        <div className="tabbar">{(Object.entries(sections) as [Section, string][]).map(([key, label]) =>
          <Button key={key} variant="outline" aria-pressed={section === key} onClick={() => setSection(key)}>{label}</Button>)}</div>
      </div>
    </Panel>
    {patient ? <Records key={patient + section} patient={patient} section={section} /> : <Empty>Selecione um paciente para consultar o histórico.</Empty>}
  </div>;
}

export default function Page() {
  return <Suspense fallback={<Feedback loading />}><Anomalies /></Suspense>;
}
