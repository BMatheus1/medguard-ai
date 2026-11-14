# Arquitetura do MedGuard AI

```mermaid
flowchart LR
    UI["Next.js no navegador"] --> Proxy["Proxy REST no Next.js"]
    Proxy --> API["FastAPI /api"]
    API --> DB[("PostgreSQL")]
    API --> Volume[("Volume privado de uploads")]
    Worker["Worker de vídeo · MediaPipe"] --> DB
    Worker --> Volume
    Seed["Comando de seed"] --> DB
    Migrations["Alembic"] --> DB
```

## Dados e acesso

As chaves demonstrativas identificam o operador e são comparadas no backend. Cada paciente tem um proprietário, e as consultas de registros relacionados aplicam o mesmo escopo. Registros ausentes e pertencentes a outro operador retornam 404. Os códigos de prontuário são únicos por operador. Chaves estrangeiras compostas asseguram que arquivo, análise, evento e alerta referenciem o mesmo paciente.

O backend gera um UUID para o caminho privado do arquivo, saneia o nome exibido, verifica MIME e assinatura básica e conta bytes durante a cópia. O limite também se aplica ao corpo multipart, com margem de 64 KiB para metadados. A criação do registro do arquivo e da análise acontece em uma transação. Falhas conhecidas na gravação removem o arquivo parcial. Uma interrupção abrupta do processo pode deixar arquivos órfãos, tratados por reconciliação futura. O download requer autorização e é enviado como anexo.

## Eventos e análises

O seed e o cadastro manual de movimentação registram `source=demo`. O campo `algorithm_version` fica vazio para registros manuais. O seed cria alertas revisáveis com evidências sintéticas. A movimentação manual cria apenas um evento. A atualização de um alerta registra a nota e a data de resolução em uma transação, com bloqueio da linha no PostgreSQL.

Os uploads criam análises pendentes. O painel conta apenas análises concluídas e alerta ativo como aberto ou em revisão. O gráfico agrega medições de todos os pacientes do operador por dia UTC nos últimos 14 dias. A escala usa as unidades indicadas na legenda, com acesso aos valores individuais nos históricos.

## Processamento de vídeo

Os protocolos em `backend/app/services` definem entradas por modalidade, eventos com evidências JSON, origem, timestamp e versão do algoritmo e o erro `ProcessingError`, com código e indicação de nova tentativa. O contrato de áudio inclui transcrição, termos críticos e características acústicas. Fusão usa eventos padronizados como entrada. Avaliação de alerta retorna uma proposta de revisão.

O worker reivindica uma linha de vídeo com `FOR UPDATE SKIP LOCKED` e grava um token de posse. Atualizações de progresso renovam o prazo de cinco minutos. Uma análise abandonada pode ser retomada após o prazo. Falhas transitórias têm até três tentativas. A conclusão grava relatório, eventos e eventuais alertas na mesma transação. O token impede que um worker atrasado publique depois da retomada. O reenvio manual é limitado a falhas e uploads antigos aguardando classificação.

O decodificador local PyAV exige o demuxer correspondente ao tipo, restringe protocolos e referências externas, checa duração, dimensões, quadros corrompidos e término prematuro. O worker lê quadros em sequência e usa OpenCV para rotação, escala e conversão RGB. MediaPipe Pose Landmarker Lite estima uma pose por quadro amostrado, com frequência alvo de 8 Hz. A API publica o relatório apenas para o operador proprietário. O navegador recebe o original autenticado e usa as coordenadas normalizadas para sobrepor o esqueleto.

| Exercício | Ângulo | Amplitude mínima | Diferença máxima |
| --- | --- | --- | --- |
| Elevação lateral dos braços | Ângulo entre quadril–ombro e ombro–cotovelo, com vértice no ombro | 70° | 20° |
| Flexão e extensão de joelhos | 180° menos o ângulo quadril–joelho–tornozelo | 55° | 18° |

A amplitude é o máximo menos o mínimo entre as amostras válidas da gravação. A regra exige ao menos 2 s de observação e cobertura válida de 70% por lado. A visibilidade e a presença dos pontos usados no ângulo devem atingir 0,60. Uma diferença simultânea acima da referência por pelo menos 0,5 s gera um evento de assimetria. Uma assimetria que dura ao menos 1 s ou uma amplitude com déficit de ao menos 15° gera um alerta de revisão técnica com severidade de atenção. Trechos sem pose confiável aparecem no relatório sem gerar alertas. `source=real` identifica medições do modelo sobre material demonstrativo, e o relatório registra as referências exatas e a versão do algoritmo com a identificação do modelo.

Exemplo de ajuste pelo ambiente:

```json
{"lateral_arm_raise":{"minimum_rom":75,"max_asymmetry":22,"alert_seconds":1.5}}
```

O modelo acompanha uma pessoa e não classifica o exercício. A comparação bilateral presume execução simultânea. O ângulo de elevação usa a direção do tronco e não distingue os planos lateral e frontal do movimento. Oclusões, câmera inclinada, perspectiva e movimento fora do enquadramento afetam as estimativas. A frequência de amostragem pode perder desvios rápidos. Um vídeo sem pessoa pode concluir com zero cobertura e medidas indisponíveis. O painel conta essa execução como concluída e registra a falta de medidas no relatório.

## Processamento de áudio

O worker usa a mesma fila e o token de posse do vídeo. Processa uma gravação por vez, com até três tentativas e espera antes de repetir falhas transitórias. Uma falha de autenticação encerra a tentativa como permanente. O operador pode solicitar novo processamento após corrigir a configuração. A conclusão grava relatório, eventos e alertas na mesma transação, com identificadores determinísticos. Um resultado concluído preserva a revisão existente.

PyAV valida e decodifica o contêiner localmente para WAV PCM mono a 16 kHz. São aceitos um stream de áudio, 1 a 8 canais, 8 a 192 kHz e até 300 segundos. A intensidade é RMS em dBFS, com energia agregada por segundo. Silêncio usa janelas de 100 ms com energia de até −45 dBFS por pelo menos 300 ms. Pausas acústicas podem incluir ruído baixo ou trechos sem voz. O ritmo usa palavras reconhecidas por minuto de gravação, incluindo pausas e todos os participantes.

O Speech Fast Transcription REST 2025-10-15 recebe apenas o WAV normalizado e retorna segmentos temporizados em pt-BR. O Language Analyze Text REST 2024-11-01 recebe somente a transcrição, com loggingOptOut e até cinco documentos de 4500 caracteres por tarefa. O relatório guarda as versões e os erros da API exibem mensagens sem chaves ou conteúdo da resposta externa.

AUDIO_TERMS e AUDIO_REVIEW_PHRASES aceitam frases separadas por barra vertical. A comparação ignora caixa, acentos e pontuação. Uma expressão configurada que apareça como sequência de palavras gera um evento. Um alerta de atenção só é gerado se a expressão também estiver na lista de revisão, corresponder a todo o segmento, tiver duração positiva e confiança Speech de pelo menos 0,80. Sentimento e acústica ficam no relatório. A regra não interpreta negação, contexto, interlocutor ou condição médica. O material enviado deve ser fictício.
