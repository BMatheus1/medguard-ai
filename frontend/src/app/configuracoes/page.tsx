"use client";

import { Badge, Feedback, Heading, Panel } from "@/components/common";
import { useApi } from "@/hooks/use-api";
import type { Integrations } from "@/types/clinical";

const integrationLabel: Record<string, string> = {
  not_configured: "Não configurado", disabled: "Desativado", video_only: "Vídeo local", video_audio: "Vídeo local e áudio Azure", configured: "Credenciais configuradas", demo: "Demonstrativo",
};

export default function Page() {
  const result = useApi<Integrations>("/integrations/status");
  const data = result.data;
  return <div className="stack">
    <Heading title="Configurações" description="Consulte as informações do ambiente e o estado dos serviços." />
    <Panel title="Aplicação"><dl className="kv">
      <div><dt>Produto</dt><dd>MedGuard AI</dd></div>
      <div><dt>Versão</dt><dd>Etapa 5</dd></div>
      <div><dt>Projeto acadêmico</dt><dd>Pós-Tech FIAP · IA para Devs</dd></div>
    </dl></Panel>
    <Feedback {...result} />
    {data && <div className="detail-grid">
      <Panel title="Ambiente e limites"><dl className="kv">
        <div><dt>Ambiente</dt><dd><Badge value="info">{integrationLabel[data.environment]}</Badge></dd></div>
        <div><dt>Limite por arquivo</dt><dd>{(data.max_upload_bytes / 1048576).toFixed(1)} MiB</dd></div>
      </dl></Panel>
      <Panel title="Integrações"><dl className="kv">
        <div><dt>Azure AI Speech</dt><dd>{integrationLabel[data.azure_speech]}</dd></div>
        <div><dt>Azure AI Language</dt><dd>{integrationLabel[data.azure_language]}</dd></div>
        <div><dt>Inferência</dt><dd>{integrationLabel[data.inference]}</dd></div>
      </dl></Panel>
    </div>}
  </div>;
}
