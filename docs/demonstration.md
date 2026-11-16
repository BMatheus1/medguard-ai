# Roteiro técnico de demonstração

Use somente os prontuários e os arquivos fictícios deste roteiro. O material de vídeo é um teste de pose derivado de uma imagem pública. A fala em português é sintetizada localmente. Os relatórios da aplicação dependem do processamento efetivamente executado.

## Preparar o ambiente

1. Siga o [README](../README.md) para instalar dependências, configurar PostgreSQL, obter o modelo Lite e aplicar as migrations. Inicie Next.js, FastAPI e os workers de vídeo, anomalias e fusão. Inicie o worker de áudio caso Azure Speech e Language estejam configurados.
2. Entre no dashboard com a chave do operador fictício. Configure a mesma chave em `MEDGUARD_OPERATOR_KEY` no terminal, por um meio que preserve o segredo. Mantenha as referências padrão dos módulos para reproduzir os casos documentados.
3. A partir de `backend/`, carregue os dados de anomalias e fusão. Para o segundo comando, use o mesmo `DATABASE_URL` e `DEMO_OPERATORS` do backend. No Compose, também é possível executar o seed de fusão no serviço backend.

   ```sh
   python -m app.services.anomalies.seed --url http://127.0.0.1:8000
   python -m app.services.fusion.scenarios --owner demo
   ```

4. Na raiz do repositório, obtenha a imagem pública `pose.jpg` indicada no [README](../README.md#analisar-vídeo). Gere os arquivos com o Python do ambiente que tem os requisitos de vídeo e, para o áudio, use PowerShell em Windows com a voz SAPI de português brasileiro.

   ```powershell
   New-Item -ItemType Directory -Force .cache/demo-academica | Out-Null
   curl.exe --fail --location https://storage.googleapis.com/mediapipe-assets/pose.jpg --output .cache/demo-academica/pose.jpg
   python datasets/prepare-video-demo.py .cache/demo-academica/pose.jpg .cache/demo-academica/pose.mp4
   ./datasets/prepare-audio-demo.ps1 -Output .cache/demo-academica/consulta.wav
   ```

   Em outras plataformas, grave este texto fictício em WAV com o gravador local do sistema.

   > Estou com falta de ar. Hoje participei de uma consulta demonstrativa. Sinto muito cansaço.

## Verificação da mídia preparada

A execução local gerou `pose.mp4` de 3 s e 61.849 bytes. O MediaPipe processou 24 amostras com cobertura de 100% nos dois lados e amplitude de 1,2° à esquerda e 2,3° à direita. A fala `consulta.wav` foi sintetizada em um canal a 22.050 Hz, tem 9,91 s e 436.936 bytes e passou na decodificação e normalização locais. A chamada Azure com essa fala ainda depende de credenciais.

## Exibir o fluxo

| Passo | Ação | Evidência a conferir |
| --- | --- | --- |
| 1. Prontuário | Abra ANOM-normal e ANOM-anomaly | Registros fictícios, séries de sinais vitais, prescrições e movimentações |
| 2. Vídeo | Envie pose.mp4 ao ANOM-normal como Elevação lateral dos braços | Status concluído, vídeo original, esqueleto e gráfico de ângulos. O clipe é estático e pode produzir amplitude reduzida |
| 3. Áudio | Envie consulta.wav ao mesmo prontuário | Player e metadados. Com Azure configurado, confira a transcrição real, timestamps, frases-chave, sentimento e acústica. Sem Azure, o upload fica pendente |
| 4. Anomalias | Abra o ANOM-anomaly e confira cada modalidade | FC de 125 bpm, alteração de 10 para 20 mg e lacuna incomum em registros manuais |
| 5. Fusão determinística | Abra FUS-coincident e filtre Fusão multimodal | Ocorrência com fontes de áudio e sinais vitais rotuladas como eventos sintéticos do seed |
| 6. Revisão | Abra o alerta correspondente na Central de alertas. Marque Em revisão, anote a justificativa e resolva | Histórico com revisão, anotação e resolução |
| 7. Idempotência | Volte ao prontuário FUS-coincident e selecione Reprocessar | Mesma ocorrência e revisão preservada |

Para exercitar a fusão com um **evento real do adaptador Azure em mídia fictícia**, aguarde a análise de áudio concluir e confirme que o relatório identificou uma expressão configurada. Registre no mesmo prontuário uma FC sintética de 125 bpm, pressão 120/80 mmHg e SpO₂ de 98%, com timestamp dentro de 15 minutos do evento de áudio. Aguarde os workers e abra as fontes da ocorrência. O timestamp de mídia usa o registro da análise como referência. Resultados e alertas dependem dos segmentos reconhecidos, da qualidade reportada e das regras configuradas.

Para a execução automatizada, consulte o [relatório de validação](validation-report.md). O cenário de teste usa MediaPipe real e transporte HTTP controlado para Azure. O caso FUS-coincident demonstra a associação a partir de eventos sem depender do serviço externo.

### Demonstração unilateral com REHAB24-6

Use localmente o recorte da gravação PM_012, câmera frontal 17, repetição 1 (quadros 170–360 a 30 fps). Em **Análise de vídeo**, selecione um prontuário fictício, **Elevação lateral dos braços**, **Unilateral** e **Direito**. Envie o recorte autorizado. Abra o relatório concluído, reproduza o vídeo com o esqueleto, confira a série direita e a cobertura e use **Ver repetição** para navegar pelo ciclo. Compare com o resultado do relatório de validação, que foi 92,4° no ciclo e 94,5° no recorte. A diferença entre os membros faz parte do protocolo. Para a entrega, cite Černek, Sedmidubsky e Budikova (SISAP 2024) no slide e mantenha o dataset fora do GitHub. [Seleção, licença e resultados](validation-report.md#validação-com-vídeos-reais-de-fisioterapia--rehab24-6)

## Ordem de navegação para a gravação

1. Entre no dashboard com a chave local e abra **Visão geral**. Mostre indicadores, gráficos e arquitetura.
2. Abra **Análise de vídeo → Histórico de uploads → Abrir análise**. Selecione o relatório unilateral concluído e mostre lado direito, série angular, cobertura, amplitude e tabela de repetições. Confira **Ver repetição** no ensaio local. Para publicação, use a mídia demonstrativa de pose para mostrar o esqueleto e mantenha as imagens do REHAB24-6 fora da captura, salvo autorização aplicável.
3. Abra **Análise de áudio → Histórico de uploads → consulta.wav**. Use o relatório já concluído. Mostre transcrição, timestamps, frases-chave, sentimento e recursos acústicos.
4. Abra **Anomalias clínicas**, escolha **ANOM-anomaly** e navegue por **Sinais vitais**, **Prescrições** e **Movimentação**. Mostre 125 bpm, histórico da dose e lacunas em registros manuais.
5. Abra **Pacientes → FUS-coincident → Linha do tempo integrada → Fusão multimodal → Evidências da associação**. Mostre as duas origens e abra a central pelo alerta associado. Use um alerta fictício ainda disponível para demonstrar revisão.
6. Termine no relatório e no índice de evidências. Reserve o último minuto para limitações e conclusão. [Roteiro cronometrado](final-presentation-script.md) · [Submissão e permissões](submission-instructions.md)
