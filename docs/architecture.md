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

No modo unilateral, `analyses.active_side` guarda o lado selecionado. Um campo nulo mantém o percurso bilateral e os relatórios históricos. O mesmo worker mede apenas a articulação ativa e persiste o protocolo e as repetições no JSON do relatório. Trechos sem pontos confiáveis interrompem a segmentação. A fase de elevação e a de retorno têm duração mínima. O motor compara amplitudes por ciclo quando existe um protocolo compatível configurado com origem. A fila, autorização, mídia privada e revisão de alertas seguem o fluxo compartilhado.

## Processamento de áudio

O worker usa a mesma fila e o token de posse do vídeo. Processa uma gravação por vez, com até três tentativas e espera antes de repetir falhas transitórias. Uma falha de autenticação encerra a tentativa como permanente. O operador pode solicitar novo processamento após corrigir a configuração. A conclusão grava relatório, eventos e alertas na mesma transação, com identificadores determinísticos. Um resultado concluído preserva a revisão existente.

PyAV valida e decodifica o contêiner localmente para WAV PCM mono a 16 kHz. São aceitos um stream de áudio, 1 a 8 canais, 8 a 192 kHz e até 300 segundos. A intensidade é RMS em dBFS, com energia agregada por segundo. Silêncio usa janelas de 100 ms com energia de até −45 dBFS por pelo menos 300 ms. Pausas acústicas podem incluir ruído baixo ou trechos sem voz. O ritmo usa palavras reconhecidas por minuto de gravação, incluindo pausas e todos os participantes.

O Speech Fast Transcription REST 2025-10-15 recebe apenas o WAV normalizado e retorna segmentos temporizados em pt-BR. O Language Analyze Text REST 2024-11-01 recebe somente a transcrição, com loggingOptOut e até cinco documentos de 4500 caracteres por tarefa. O relatório guarda as versões e os erros da API exibem mensagens sem chaves ou conteúdo da resposta externa.

AUDIO_TERMS e AUDIO_REVIEW_PHRASES aceitam frases separadas por barra vertical. A comparação ignora caixa, acentos e pontuação. Uma expressão configurada que apareça como sequência de palavras gera um evento. Um alerta de atenção só é gerado se a expressão também estiver na lista de revisão, corresponder a todo o segmento, tiver duração positiva e confiança Speech de pelo menos 0,80. Sentimento e acústica ficam no relatório. A regra não interpreta negação, contexto, interlocutor ou condição médica. O material enviado deve ser fictício.

## Detecção em registros estruturados

Os cadastros gravam o registro e a análise pendente na mesma transação. O worker usa o token de posse e as tentativas da fila existente. A publicação usa bloqueio por paciente e IDs derivados do prontuário, regra, evidência de origem e versão da configuração. Reexecutar com a mesma versão preserva os eventos e suas revisões. Alterar parâmetros produz uma nova versão. O histórico de detecções continua disponível, inclusive para achados que deixaram de ocorrer.

- **Sinais vitais.** Limites de demonstração são 50–110 bpm, 90–155 e 55–100 mmHg, e 92–100% para SpO₂. A mudança abrupta compara a taxa por hora com mediana e MAD das últimas 30 taxas, após cinco antecedentes. Ignora intervalos acima de 180 minutos e timestamps duplicados para essa comparação. O perfil multivariado usa distância RMS dos escores robustos das quatro variáveis em relação a até 60 registros anteriores, com mínimo de 20. As escalas têm pisos de 5, 7, 5 e 1 nas unidades correspondentes. Os limiares padrão dos dois escores são 4. Não há imputação.
- **Prescrições.** Revisões mantêm snapshots anteriores e posteriores. Comparam dose numérica somente na mesma unidade, com razão mínima padrão de 1,5, além de mudanças de frequência, suspensão e reinício. Duplicações comparam medicamento, dose e frequência normalizados entre prescrições vigentes na data UTC da análise. Uma política pode definir frequências aceitas por medicamento fictício.
- **Movimentação.** A origem é o registro manual demonstrativo. A lacuna entre registros é sinalizada quando excede três vezes a mediana de até 30 lacunas antecedentes e 24 h. O detector diário usa a mediana de até 14 dias completos anteriores, depois de cinco dias antecedentes. Sinaliza razão acima de 2 ou abaixo de 1/2 com desvio mínimo. Horários fora de 06h–22h UTC aparecem como eventos. Ausência de registros indica uma lacuna documental.

ANOMALY_RULES aceita vital_limits, max_gap_minutes, jump_score, joint_score, dose_ratio, allowed_frequencies, movement_hours, movement_gap_ratio, movement_count_ratio e review_rules. Por padrão, limites vitais, alteração de dose, duplicação e lacuna incomum geram alertas de atenção. Exemplo de configuração: {"dose_ratio":2,"allowed_frequencies":{"composto fictício":["1x/dia"]}}.

A avaliação usa séries sintéticas rotuladas por cenário. A matriz é [[VN, FP], [FN, VP]]. Os cenários exercitam a lógica e o perfil causal sem dados futuros. O resultado não estima desempenho clínico nem generalização a pacientes reais. A série histórica limitada motivou o uso de um perfil multivariado robusto em vez de um modelo treinado. As prescrições e a movimentação usam regras demonstrativas e não fazem avaliação farmacológica ou inferência de atividade física.

Na execução local de referência, precisão, recall e F1 foram 1,00 nos quatro grupos e houve zero falsos alertas. Os tempos incluem geração e processamento dos cenários e variam com o ambiente.

| Grupo | Matriz [[VN, FP], [FN, VP]] | Tempo |
| --- | --- | --- |
| Limites vitais | [[2, 0], [0, 1]] | 3,18 ms |
| Perfil multivariado | [[1, 0], [0, 1]] | 1,82 ms |
| Prescrições | [[1, 0], [0, 2]] | 1,02 ms |
| Movimentação | [[1, 0], [0, 2]] | 1,02 ms |

## Fusão multimodal

```mermaid
flowchart LR
    Workers["Workers de vídeo, áudio e anomalias"] --> Events["Eventos originais + fila PostgreSQL"]
    Events --> Fusion["Worker de fusão"]
    Fusion --> Occurrences["Ocorrências e alertas"]
    Occurrences --> Timeline["API e linha do tempo Next.js"]
    Review["Revisão pelo operador"] --> Timeline
```

O contrato MultimodalFusionService recebe os EventOut de um prontuário. O worker carrega os eventos no escopo desse paciente, cujo proprietário identifica o operador. O timestamp é convertido para UTC. Vídeo e áudio usam a extensão do intervalo start/end relativa ao timestamp do evento, quando válida. Os demais eventos usam o timestamp pontual. Os tempos de mídia existentes são ancorados no registro da análise e podem divergir do momento da gravação.

| Regra | Condição | Janela padrão |
| --- | --- | --- |
| audio_vitals | Expressão identificada em áudio e evento de sinais vitais | 15 min |
| video_movement | Desvio biomecânico em vídeo e padrão incomum de movimentação | 30 min |
| distinct_sources | Par de modalidades distintas sem regra específica | 10 min |

FUSION_RULES aceita as chaves audio_vitals_minutes, video_movement_minutes e general_minutes. A distância é o intervalo entre o fim do primeiro evento e o início do segundo, ou zero quando os intervalos se sobrepõem. Uma regra específica tem precedência sobre a regra geral. As regras específicas podem gerar atenção quando as duas fontes têm qualidade reconhecida. A regra geral é informativa. Qualidade faltante ou abaixo de 0,60 para confiança de áudio ou qualidade de pose torna a associação inconclusiva. Os scores das modalidades permanecem nas evidências originais. Os registros manuais de movimentação aparecem na linha do tempo. Apenas os eventos de anomalia derivados deles entram na fusão.

A associação é um ClinicalEvent de modalidade fusion. O JSON guarda a regra, versão, IDs das fontes, janela, intervalo, qualidade e datas de criação e atualização. O ID deriva do paciente, da regra e do par ordenado de IDs. O Alert existente guarda o estado atual e suas notas. AlertReview registra cada nova revisão como entrada individual. Resoluções anteriores à migration continuam visíveis pelo timestamp armazenado no alerta. As fontes seguem acessíveis pelo ID original. Relatórios de áudio e vídeo só aparecem quando produzidos pelos respectivos workers.

A conclusão com novos eventos agenda a fusão na mesma transação. O bloqueio por paciente permite reaproveitar um trabalho pendente e serializa a publicação. O worker reconsidera o histórico do paciente, permitindo que eventos atrasados produzam novos pares. Repetições do mesmo par e regra preservam ocorrência e alerta. Mudanças de parâmetros não retiram associações históricas que saíram da janela. O custo cresce com o número de pares dentro das janelas. A atualização é periódica e associações temporais servem para revisão técnica, sem inferência causal ou diagnóstico.

A avaliação gera sete cenários rotulados e mede correspondência de pares sobre eventos sintéticos. Não representa desempenho clínico. O teste de integração publica um evento atrasado em transação separada e verifica a preservação da revisão após nova execução. Na execução local, a avaliação registrou precisão, recall e F1 de 1,00, zero agrupamentos falsos, quatro eventos sem associação e 0,654 ms no motor para sete cenários. Esse tempo exclui banco, fila e interface.
