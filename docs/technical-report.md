# MedGuard AI — Relatório técnico

**FIAP · Pós-Tech · IA para Devs · Tech Challenge Fase 4**
**Data de referência** 14 de novembro de 2026
**Código avaliado** [commit 6d77090](https://github.com/BMatheus1/medguard-ai/commit/6d7709069cc9c3803c135fa46939804b322192b5)

## 1. Introdução

A revisão de registros de acompanhamento exige reunir informações de naturezas diferentes. Um trecho de vídeo, uma expressão transcrita, uma medição e uma alteração de prescrição podem estar distribuídos entre relatórios e históricos. Isso dificulta localizar a evidência original quando o operador precisa decidir se uma ocorrência merece revisão.

O objetivo geral do MedGuard AI é integrar essas fontes em um ambiente acadêmico de monitoramento. Os objetivos específicos são estimar pose em vídeos de exercícios, transcrever consultas fictícias em português brasileiro, identificar desvios em séries de sinais vitais, comparar versões de prescrições, examinar padrões de registros manuais de movimentação, associar eventos no tempo e manter uma trilha de revisão dos alertas. Os resultados servem à revisão técnica humana.

## 2. Arquitetura

O frontend Next.js usa React, TypeScript, Tailwind CSS e Recharts. Um proxy de mesma origem encaminha requisições REST ao FastAPI. O backend em Python usa Pydantic, SQLAlchemy e Alembic. O PostgreSQL guarda prontuários, análises, eventos e revisões. Os arquivos de mídia ficam em volume privado e seu acesso é verificado por operador. Workers de vídeo, áudio, anomalias e fusão compartilham a fila PostgreSQL. Os workers usam bloqueios de linha, token de posse e tentativas limitadas. [Arquitetura e contratos](architecture.md)

```mermaid
flowchart LR
    UI["Dashboard e prontuário · Next.js"] --> API["Proxy REST e FastAPI"]
    API --> DB[("PostgreSQL · fila, eventos e revisões")]
    API --> Media[("Volume privado de mídia")]
    DB --> Video["Worker de vídeo · MediaPipe"]
    DB --> Audio["Worker de áudio · PyAV"]
    DB --> Anomaly["Worker de anomalias"]
    Media --> Video
    Media --> Audio
    Audio --> Speech["Azure AI Speech"]
    Audio --> Language["Azure AI Language"]
    Video --> DB
    Audio --> DB
    Anomaly --> DB
    DB --> Fusion["Worker de fusão"]
    Fusion --> DB
```

A integração envia WAV normalizado ao Azure Speech e envia a transcrição ao Azure Language. Os identificadores do prontuário ficam no backend. A aplicação mantém histórico e uploads disponíveis quando faltam credenciais. A linha do tempo consulta a API a cada cinco segundos. As configurações de execução e os endpoints estão descritos no projeto. [README](../README.md)

## 3. Metodologia

Os prontuários, sinais vitais, prescrições, registros de movimentação e cenários de associação são sintéticos. Os testes de geometria usam landmarks definidos para os casos esperados. A verificação positiva de vídeo usa um clipe de três segundos derivado de uma imagem pública do MediaPipe. O WAV de um segundo usado no teste de integração é gerado para exercitar a decodificação e usa respostas HTTP controladas no adaptador Azure. O pacote de demonstração inclui uma fala fictícia em português brasileiro, separada do WAV de teste. [Geração de dados](../datasets/README.md) [Roteiro](demonstration.md)

Os módulos registram as referências e a versão do algoritmo nas evidências. A validação combinou testes unitários, integração com banco descartável, um cenário que percorre os workers e um teste da linha do tempo no navegador. Os experimentos com rótulos medem a correspondência com resultados esperados em cenários construídos para esse fim. [Plano e ambiente de validação](validation-report.md)

## 4. Implementação

### 4.1 Vídeo

O worker valida MP4 ou WebM, com limite de 120 s e resolução de até 2.073.600 pixels por quadro. PyAV decodifica a mídia em sequência. OpenCV prepara os quadros para o MediaPipe Pose Landmarker Lite, com frequência alvo de 8 Hz. O sistema calcula o ângulo de elevação dos braços e a flexão dos joelhos a partir das articulações detectadas. A amplitude é a diferença entre o maior e o menor ângulo válido de cada lado.

As referências iniciais de amplitude e diferença máxima entre lados são 70° e 20° para braços e 55° e 18° para joelhos. A medida exige visibilidade e presença de pelo menos 0,60 e cobertura mínima de 70% por lado para amplitude. O relatório mostra esqueleto, séries angulares e intervalos com evidências. [Processamento de vídeo](architecture.md#processamento-de-vídeo)

### 4.2 Áudio

O worker aceita WAV, MP3 e M4A de até 300 s e converte para PCM mono a 16 kHz. O Azure Speech Fast Transcription, API 2025-10-15, devolve segmentos em `pt-BR` com timestamps. O Azure Language Analyze Text, API 2024-11-01, extrai frases-chave e estima o sentimento por bloco de texto. A camada local localiza expressões configuradas e calcula energia em dBFS, pausas e ritmo aproximado. Usa janelas de 100 ms e considera segmentos de silêncio abaixo ou no limiar de −45 dBFS por pelo menos 300 ms. [Processamento de áudio](architecture.md#processamento-de-áudio)

### 4.3 Sinais vitais

A detecção usa limites demonstrativos para frequência cardíaca, pressão sistólica, pressão diastólica e SpO₂. A taxa de mudança por hora é comparada com a mediana e o desvio absoluto mediano de até 30 taxas anteriores, com pelo menos cinco antecedentes. A análise multivariada calcula a distância RMS de escores robustos. Usa pelo menos 20 registros anteriores e até 60, sem imputação. Intervalos acima de 180 min e timestamps duplicados ficam fora da comparação de taxas. [Detecção em registros estruturados](architecture.md#detecção-em-registros-estruturados)

### 4.4 Prescrições

Cada revisão mantém os valores anteriores e posteriores. O serviço identifica alterações de dose numérica na mesma unidade, mudanças de frequência, suspensões, reinícios e duplicações de prescrições vigentes. A razão padrão para mudança de dose é 1,5. As regras operam sobre registros estruturados com medicamentos fictícios. [Regras de prescrição](../backend/app/services/anomalies/rules.py)

### 4.5 Movimentação

A referência individual usa os intervalos entre registros manuais e a frequência diária. Uma lacuna se torna elegível quando ultrapassa 24 h e três vezes a mediana dos intervalos anteriores, conforme os parâmetros padrão. A análise de frequência compara a contagem com a mediana dos dias completos anteriores. Também registra horários fora da faixa de 06h a 22h UTC. A origem manual permanece visível. [Regras de movimentação](../backend/app/services/anomalies/rules.py)

### 4.6 Correlação multimodal

O worker normaliza horários para UTC e forma pares de modalidades distintas do mesmo prontuário. As janelas padrão são 15 min para áudio e sinais vitais, 30 min para vídeo e movimentação e 10 min para a regra geral. Intervalos sobrepostos têm distância zero. Qualidade insuficiente gera ocorrência inconclusiva. IDs derivados do par e da regra tornam o reprocessamento idempotente e preservam as revisões. [Fusão multimodal](architecture.md#fusão-multimodal)

### 4.7 Alertas e revisão

Os workers criam alertas de atenção quando atendem aos critérios configurados. No vídeo, os critérios padrão incluem assimetria por pelo menos 1 s ou déficit de amplitude de pelo menos 15°. No áudio, a revisão exige uma expressão da lista de revisão que corresponda ao segmento completo, com duração positiva e confiança de pelo menos 0,80. Na fusão, regras específicas podem gerar atenção quando as evidências são adequadas. O operador consulta as fontes, registra uma observação e pode marcar o alerta em revisão ou resolvido. [Validação do ciclo do alerta](../backend/tests/test_validation.py)

## 5. Resultados

A Etapa 6 passou em 50 testes no PostgreSQL em 12,98 s. A reexecução da Etapa 7 também passou em 50 testes, em 14,89 s. As verificações anteriores incluíram um teste focado no SQLite, lint, análise de tipos, build Next.js com Webpack, Alembic e um teste no Chromium. O cenário integrado registrou uma ocorrência de áudio com sinais vitais, resolveu o alerta e confirmou a preservação da nota após reprocessamento. O MediaPipe produziu landmarks e ângulos no clipe de referência. Os adaptadores Azure foram exercitados com respostas controladas. [Evidências da Etapa 6](validation-report.md)

| Avaliação sintética | Matriz [[VN, FP], [FN, VP]] | Precisão | Recall | F1 | Falsos alertas ou agrupamentos | Tempo |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Limites de sinais vitais | [[2, 0], [0, 1]] | 1,00 | 1,00 | 1,00 | 0 | 3,18 ms |
| Perfil multivariado de sinais vitais | [[1, 0], [0, 1]] | 1,00 | 1,00 | 1,00 | 0 | 1,82 ms |
| Prescrições | [[1, 0], [0, 2]] | 1,00 | 1,00 | 1,00 | 0 | 1,02 ms |
| Movimentação | [[1, 0], [0, 2]] | 1,00 | 1,00 | 1,00 | 0 | 1,02 ms |
| Fusão | Matriz não registrada pelo avaliador | 1,00 | 1,00 | 1,00 | 0 | 0,654 ms |

A avaliação de anomalias abrange 11 cenários distribuídos em quatro grupos. A de fusão abrange sete cenários e registrou quatro eventos sem associação. Na reexecução da Etapa 7, as matrizes e os resultados de classificação se repetiram. Os tempos dos quatro grupos de anomalias foram 13,58, 5,55, 1,63 e 1,89 ms, respectivamente, e o da fusão foi 1,434 ms. O tempo da fusão acima mede somente a avaliação local, sem fila, banco ou interface. Os exemplos incluem frequência cardíaca de 125 bpm diante do limite demonstrativo de 110, dose fictícia de 10 para 20 mg e lacuna de dois dias sem registros manuais. [Experimentos e parâmetros](architecture.md)

| Operação no fluxo integrado | Tempo |
| --- | ---: |
| Worker de vídeo, 48 quadros e 86.941 bytes | 1.029,64 ms |
| Worker de áudio, 1 s e 32.044 bytes, com transporte controlado | 35,99 ms |
| Sinais vitais, um trabalho | 13,42 ms |
| Prescrições, dois trabalhos | 23,10 ms |
| Movimentação, sete trabalhos | 111,88 ms |
| Worker de fusão, um trabalho | 31,35 ms |
| Consulta autenticada da linha do tempo | 26,27 ms |
| Filtro e abertura das evidências no navegador | 278,72 ms |

Os tempos dos workers vêm de uma rodada local e incluem obtenção de um trabalho disponível, processamento e persistência. A espera na fila e a carga sustentada ficaram fora da medição. [Ambiente e metodologia de medição](validation-report.md#tempos-observados)

### Protocolo unilateral e avaliação com REHAB24-6

No modo bilateral, o worker mantém a comparação entre lados. No modo unilateral, o upload guarda o lado ativo e o relatório calcula apenas os ângulos e a cobertura daquele lado. Para o ombro, o Pose Landmarker estima os pontos 3D de quadril, ombro e cotovelo. O motor aplica o arcocosseno do produto escalar normalizado dos vetores com origem no ombro. A amplitude é a diferença entre o maior e o menor ângulo válido. A projeção 2D informa a sobreposição, enquanto a confiança dos pontos 2D e 3D controla a aceitação de cada medida. Uma única vista limita a observação de profundidade, sobretudo em oclusões e movimentos fora do plano.

A segmentação detecta excursão, pico e retorno em blocos consecutivos de amostras confiáveis. Salto acima da excursão mínima, retorno dentro da tolerância e duração mínima em cada fase são critérios técnicos para identificar um ciclo. A amplitude por ciclo usa somente seu intervalo. Quando a cobertura ou duração não basta, a análise retorna qualidade insuficiente. Com qualidade suficiente mas sem retorno detectável, a contagem fica inconclusiva. A amplitude mínima para revisão depende de referência explícita por exercício e lado, com origem registrada.

Na avaliação do exercício Arm Abduction, 12 repetições de seis voluntários, recortadas pelas anotações do REHAB24-6, tiveram cobertura angular direita de 100% e um ciclo detectado por recorte. Não houve intervalo de assimetria no modo unilateral. As classes de execução global apresentam amplitudes sobrepostas na amostra ampliada e não fornecem referência angular nem critérios equivalentes aos eventos do motor. A análise foi descritiva. A amostra não estabelece desempenho clínico. [Procedimento, dados e resultados por repetição](validation-report.md#validação-com-vídeos-reais-de-fisioterapia--rehab24-6)

O ensaio com consulta fictícia no Docker obteve HTTP 200 no Azure Speech e nas duas operações do Azure Language. O sistema persistiu três trechos com timestamps, frases-chave e sentimento negativo, com escore 0,89. [Evidência da chamada real](validation-report.md#azure-real-e-evidências-ponta-a-ponta)

## 6. Evidências e rastreabilidade

O PDF original da FIAP não foi localizado no workspace. A tabela usa os requisitos funcionais documentados no projeto. A conferência literal com o enunciado permanece pendente.

| Requisito documentado | Módulo | Algoritmo | Implementação | Teste | Resultado observado | Estado |
| --- | --- | --- | --- | --- | --- | --- |
| Análise de vídeos clínicos | Vídeo | Pose Landmarker, ângulos e regras de amplitude e simetria | [pose.py](../backend/app/services/video/pose.py), [measure.py](../backend/app/services/video/measure.py) | [Inferência](../backend/tests/test_video_inference.py), [geometria](../backend/tests/test_video_geometry.py) | Esqueleto e ângulos persistidos, com desvios e baixa cobertura testados | Validado em referência demonstrativa |
| Análise de áudios de consultas | Áudio | PCM, RMS, pausas e busca de expressões | [acoustics.py](../backend/app/services/audio/acoustics.py), [azure.py](../backend/app/services/audio/azure.py) | [Áudio](../backend/tests/test_audio.py) | Decodificação e características verificadas, segmentos persistidos com respostas controladas | Validação parcial |
| Anomalias de sinais vitais | Anomalias | Limites, mediana e MAD, distância multivariada robusta | [rules.py](../backend/app/services/anomalies/rules.py) | [Anomalias](../backend/tests/test_anomalies.py) | Desvios e dados insuficientes identificados | Validado em cenários sintéticos |
| Alterações em prescrições | Prescrições | Comparação de versões, dose e duplicação | [patients.py](../backend/app/api/patients.py), [rules.py](../backend/app/services/anomalies/rules.py) | [Anomalias](../backend/tests/test_anomalies.py) | Versões e alertas preservados no histórico | Validado em cenários sintéticos |
| Movimentação de pacientes | Anomalias | Mediana de lacunas e referência diária individual | [rules.py](../backend/app/services/anomalies/rules.py) | [Anomalias](../backend/tests/test_anomalies.py) | Lacuna incomum detectada em registros manuais | Validado em cenários sintéticos |
| Fusão multimodal | Fusão e linha do tempo | Associação temporal por paciente e par de fontes | [rules.py](../backend/app/services/fusion/rules.py), [timeline.tsx](../frontend/src/features/fusion/timeline.tsx) | [Fusão](../backend/tests/test_fusion.py), [Chromium](../frontend/tests/monitoring-smoke.mjs) | Associação, acesso a fontes e evento atrasado verificados | Validado em banco e navegador |
| Integração Azure | Speech e Language | Integrações REST para transcrição, frases-chave e sentimento | [azure.py](../backend/app/services/audio/azure.py) | [Áudio](../backend/tests/test_audio.py), [Validação](../backend/tests/test_validation.py) | Contratos, persistência, autenticação rejeitada, timeout e limite exercitados | Azure real verificado com áudio fictício |
| Alertas automáticos | Workers e central | Regras por modalidade, limiares e trilha de revisão | [monitoring.py](../backend/app/api/monitoring.py), [worker de fusão](../backend/app/services/fusion/worker.py) | [Validação](../backend/tests/test_validation.py) | Alerta criado, resolvido e preservado após reprocessamento | Validado no fluxo demonstrativo |

## 7. Discussão

O clipe estático verifica a inferência e a integridade do relatório. Os recortes do REHAB24-6 verificam a segmentação em exercícios completos previamente anotados. Oclusão, perspectiva e baixa confiança podem reduzir a cobertura. Na análise de áudio, ruído, mudanças de interlocutor, negação e contexto podem alterar a interpretação. A qualidade da transcrição em consultas ainda depende de uma avaliação com gravações rotuladas.

A irregularidade de horários e a falta de registros podem enfraquecer referências individuais. Um intervalo na movimentação descreve ausência de anotação. Na fusão, prontuários com muitos eventos podem concentrar coincidências temporais e produzir falsos positivos. A proximidade temporal fundamenta apenas a seleção de ocorrências para revisão. Os experimentos pequenos servem à verificação funcional e não sustentam estimativas de generalização clínica.

O Docker Compose foi validado com PostgreSQL e com persistência após reinício. [Evidências no Docker Desktop](validation-report.md#validação-no-docker-desktop) A qualidade e os custos dos serviços Azure dependem do recurso e da região usados.

## 8. Conclusão

O projeto integrou mídia e registros estruturados em um histórico consultável com evidências de origem e revisão humana. Os testes confirmaram a comunicação entre os módulos, o processamento de pose, a persistência das ocorrências e a preservação da revisão. O serviço Azure e o Compose foram verificados em ambiente de demonstração. A conferência literal com o PDF da FIAP permanece pendente. Uma avaliação clínica futura dependeria de dados autorizados e rotulados, protocolos adequados e revisão especializada.

## 9. Referências

- Google AI Edge. Documentação do [MediaPipe Pose Landmarker](https://developers.google.com/edge/mediapipe/solutions/vision/pose_landmarker), [modelo Lite](https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/1/pose_landmarker_lite.task) e [imagem pública de teste](https://storage.googleapis.com/mediapipe-assets/pose.jpg).
- Microsoft Learn. [Azure Speech Fast Transcription, REST API 2025-10-15](https://learn.microsoft.com/en-us/rest/api/speechtotext/transcriptions/transcribe?view=rest-speechtotext-2025-10-15) e [Azure Language Analyze Text, REST API 2024-11-01](https://learn.microsoft.com/en-us/rest/api/language/analyze-text/analyze-text/analyze-text?view=rest-language-analyze-text-2024-11-01).
- PyAV. [Documentação de contêineres, codecs e quadros](https://pyav.basswood.io/docs/stable/). As versões usadas pelo projeto estão em [requirements-video.txt](../backend/requirements-video.txt).
- FastAPI, SQLAlchemy e PostgreSQL. [FastAPI](https://fastapi.tiangolo.com/), [SQLAlchemy 2.0](https://docs.sqlalchemy.org/en/20/) e [bloqueios em SELECT no PostgreSQL](https://www.postgresql.org/docs/current/sql-select.html).
- Vercel. [Documentação do Next.js App Router](https://nextjs.org/docs/app).
- MedGuard AI. [Geradores e dados de demonstração](../datasets/README.md), [arquitetura](architecture.md) e [relatório de validação](validation-report.md).
- Černek, A., Sedmidubsky, J. e Budikova, P. (2024). REHAB24-6: Physical Therapy Dataset for Analyzing Pose Estimation Methods. 17th International Conference on Similarity Search and Applications (SISAP), Springer. [Registro REHAB24-6 v1 no Zenodo](https://zenodo.org/records/13305826).
