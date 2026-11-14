"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { Feedback } from "@/components/common";
import { useSession } from "@/components/session";
import { Button } from "@/components/ui/button";
import { api, errorMessage } from "@/lib/api";
import type { Patient } from "@/types/clinical";

const schema = z.object({
  name: z.string().trim().min(1, "Informe um nome fictício.").max(120),
  birth_date: z.iso.date("Informe uma data válida.").refine(
    (value) => value <= new Date().toISOString().slice(0, 10), "A data deve estar no passado ou ser hoje."),
  sex: z.enum(["", "female", "male", "other"]),
  record_code: z.string().trim().regex(/^[A-Za-z0-9-]{1,32}$/, "Use até 32 letras, números ou hífens."),
  monitoring: z.boolean(),
});

export function PatientForm({ patient, onSaved, cancel }: {
  patient?: Patient; onSaved: (patient: Patient) => void; cancel: () => void;
}) {
  const { key } = useSession();
  const { register, handleSubmit, setError, formState: { errors, isSubmitting } } = useForm<z.infer<typeof schema>>({
    resolver: zodResolver(schema),
    defaultValues: { name: patient?.name ?? "", birth_date: patient?.birth_date ?? "",
      sex: patient?.sex ?? "", record_code: patient?.record_code ?? "", monitoring: patient?.monitoring ?? false },
  });
  return <form className="stack" noValidate onSubmit={handleSubmit(async (data) => {
    try {
      const saved = await api<Patient>(patient ? `/patients/${patient.id}` : "/patients", key, {
        method: patient ? "PATCH" : "POST", body: JSON.stringify({ ...data, sex: data.sex || null }),
      });
      onSaved(saved);
    } catch (error) { setError("root", { message: errorMessage(error) }); }
  })}>
    <div className="form-grid">
      <label>Nome fictício<input {...register("name")} aria-invalid={Boolean(errors.name)} />
        {errors.name && <span className="field-error" role="alert">{errors.name.message}</span>}</label>
      <label>Código de prontuário<input {...register("record_code")} aria-invalid={Boolean(errors.record_code)} />
        {errors.record_code && <span className="field-error" role="alert">{errors.record_code.message}</span>}</label>
      <label>Data de nascimento<input type="date" {...register("birth_date")} aria-invalid={Boolean(errors.birth_date)} />
        {errors.birth_date && <span className="field-error" role="alert">{errors.birth_date.message}</span>}</label>
      <label>Sexo<select {...register("sex")}>
        <option value="">Não informado</option><option value="female">Feminino</option>
        <option value="male">Masculino</option><option value="other">Outro</option>
      </select></label>
    </div>
    <label className="checkbox"><input type="checkbox" {...register("monitoring")} /> Paciente em monitoramento</label>
    <Feedback error={errors.root?.message} />
    <div className="flex gap-2"><Button disabled={isSubmitting}>{isSubmitting ? "Salvando…" : "Salvar paciente"}</Button>
      <Button type="button" variant="outline" onClick={cancel}>Cancelar</Button></div>
  </form>;
}
