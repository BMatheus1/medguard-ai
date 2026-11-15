# MedGuard AI — Roteiro final de apresentação

**Duração alvo de 14:00. Limite de 15:00.** As marcas incluem navegação e pausas. Use a narração como guia e fale enquanto mostra a evidência. Prepare os resultados antes de começar. [Preparação da gravação](recording-checklist.md) · [Reprodução técnica](demonstration.md)

| Bloco | Início–fim | Duração |
| --- | --- | ---: |
| Introdução | 0:00–1:00 | 1:00 |
| Arquitetura | 1:00–2:30 | 1:30 |
| Vídeo | 2:30–5:00 | 2:30 |
| Áudio e Azure | 5:00–7:00 | 2:00 |
| Anomalias | 7:00–9:30 | 2:30 |
| Fusão e alertas | 9:30–11:30 | 2:00 |
| Resultados | 11:30–13:00 | 1:30 |
| Limitações e conclusão | 13:00–14:00 | 1:00 |

## 0:00–1:00 · Introdução

**Narração.** “Este é o MedGuard AI, nosso projeto para o Tech Challenge da FIAP. Durante um acompanhamento, o vídeo de um exercício, o áudio de uma consulta e os dados do prontuário podem ficar em lugares diferentes. A proposta é reunir essas evidências e facilitar a revisão por um operador. Vou mostrar com dados fictícios como um registro entra no sistema, vira um evento e pode chegar à central de alertas.”

**Tela e ação.** Comece no dashboard, com sessão aberta. Aponte os indicadores e abra Pacientes. Mostre ANOM-normal e ANOM-anomaly.

**Evidência.** Prontuários demonstrativos e acesso às análises por paciente.

## 1:00–2:30 · Arquitetura

**Narração.** “O painel usa Next.js e conversa com uma API FastAPI. O PostgreSQL guarda os registros, a fila e o histórico das revisões. Os arquivos ficam em armazenamento privado. Quatro workers processam vídeo, áudio, anomalias e fusão. Quando surgem novos eventos, a fusão pode enfileirar uma revisão de combinações daquele paciente. O painel consulta a linha do tempo a cada cinco segundos.”

**Tela e ação.** Mostre o diagrama renderizado. Siga o caminho entre a API, o banco, os workers e o painel.

**Evidência.** Fila PostgreSQL, escopo por operador e atualização periódica. [Diagrama](technical-report.md#2-arquitetura)

## 2:30–5:00 · Visão computacional

**Narração.** “Seleciono o exercício e envio um clipe demonstrativo. O worker decodifica o vídeo, estima a pose com MediaPipe e calcula os ângulos ao longo do tempo. Neste clipe de referência, a imagem se mantém praticamente estática. Isso explica a amplitude reduzida que aparece no relatório. Posso conferir a sobreposição do esqueleto, comparar os lados e abrir o trecho que originou o desvio.”

**Tela e ação.** Em Análise de vídeo, selecione ANOM-normal, marque Elevação lateral dos braços e envie `pose.mp4`. Abra o relatório pré-processado no histórico. Reproduza alguns segundos, mostre o esqueleto, o gráfico e clique em **Ver trecho**.

**Evidência.** Clipe de 3 s, 24 amostras e amplitude observada de 1,2° à esquerda e 2,3° à direita na referência preparada. O teste representa pose estática, com geometria de exercícios completos exercitada por sequências controladas nos testes. [Geração e verificação](demonstration.md)

## 5:00–7:00 · Áudio e Azure

**Narração com resultado real disponível.** “Esta fala é fictícia. O worker normaliza o áudio e solicita a transcrição em português brasileiro ao Azure Speech. O Azure Language extrai frases-chave e estima o sentimento do texto. Vou abrir um trecho pelo timestamp e mostrar como o painel destaca as expressões de interesse. Uma expressão extraída requer interpretação humana.”

**Narração para o modo local desta revisão.** “O player reproduz a gravação fictícia. Neste ambiente, os serviços Azure estão sem configuração. O upload fica pendente. Os testes verificaram timestamps, frases-chave e sentimento com respostas controladas. A validação no serviço real ainda está pendente.”

**Tela e ação.** Envie `consulta.wav` e abra o áudio preparado. Reproduza poucos segundos. Se houver um relatório produzido por Azure durante o ensaio, mostre os segmentos, os termos e o sentimento que efetivamente aparecerem. Caso contrário, mostre o status pendente e a indicação de indisponibilidade.

**Evidência.** WAV local de 9,91 s. Reprodução local e integração controlada são verificações distintas. [Validação Azure](validation-report.md#resultados-e-evidências)

## 7:00–9:30 · Anomalias clínicas

**Narração.** “Neste prontuário fictício, a frequência cardíaca de 125 supera o limite demonstrativo de 110. No histórico de prescrições, a dose mudou de 10 para 20 miligramas e a interface preservou as duas versões. Na movimentação, o sistema analisa a frequência e os intervalos das anotações. Aqui ele identificou uma lacuna incomum no registro manual.”

**Tela e ação.** Em Anomalias clínicas, selecione ANOM-anomaly. Mostre o ponto no gráfico, abra a evidência, mude para Prescrições e expanda o histórico. Termine na aba Movimentação com a lacuna selecionada.

**Evidência.** Valor e referência, comparação entre versões e origem manual do registro. [Regras](technical-report.md#4-implementação)

## 9:30–11:30 · Fusão multimodal e alertas

**Narração.** “Neste prontuário, o seed fornece um evento de áudio e outro de sinais vitais. A regra associa eventos de modalidades diferentes do mesmo paciente dentro de uma janela configurada. Posso ver os horários, os parâmetros e abrir cada origem. Vou marcar o alerta em revisão, acrescentar uma nota e resolver. O reprocessamento preserva o histórico.”

**Tela e ação.** Abra FUS-coincident. Filtre Fusão multimodal, abra as duas evidências e siga o link de revisão. Registre uma observação fictícia, resolva o alerta e volte à linha do tempo.

**Evidência.** Dois eventos **sintéticos do seed** com diferença de cinco minutos e janela padrão de 15 minutos. A revisão e a resolução são ações reais do operador no aplicativo. A combinação indica proximidade temporal.

## 11:30–13:00 · Resultados

**Narração.** “A suíte em PostgreSQL passou com 50 testes. Os exemplos rotulados de anomalias e fusão tiveram precisão, recall e F1 de 1,00. Esses conjuntos são pequenos e construídos para verificar regras. Na rodada local de ponta a ponta, o worker de vídeo levou aproximadamente um segundo e o de fusão, 31 milissegundos, incluindo processamento e persistência.”

**Tela e ação.** Mostre a tabela do relatório. Destaque 11 cenários de anomalias e sete de fusão, matrizes de confusão e tempos observados.

**Evidência.** Métricas sintéticas, verificação no Chromium e tempos locais. Os resultados sustentam a verificação funcional dos casos apresentados. [Resultados](technical-report.md#5-resultados)

## 13:00–14:00 · Limitações e conclusão

**Narração.** “O projeto reúne evidências e dá ao operador uma trilha para revisão. As medidas dependem de enquadramento, qualidade da gravação e completude dos registros. Os alertas dependem de regras, e a aplicação tem finalidade demonstrativa, sem diagnóstico clínico. Ainda precisamos confirmar Azure real e o ambiente Docker completo, além de conferir a entrega com o enunciado original.”

**Tela e ação.** Mostre as limitações do relatório e o checklist. Encerre com o link do repositório e do relatório.

**Evidência.** Validação clínica pendente e estados separados para Azure, Docker e entrega acadêmica. [Checklist da entrega](delivery-checklist.md)
