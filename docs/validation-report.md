# Relatório de validação do MedGuard AI

A validação em Docker e com Azure real de 16 de novembro de 2026 está no [registro complementar](#validação-no-docker-desktop). Os resultados anteriores abaixo descrevem a Etapa 6 no ambiente local da época.

## Versão e ambiente

Validação em 14 de novembro de 2026. A linha de base da Etapa 5 foi publicada na branch main no commit [013dd8c](https://github.com/BMatheus1/medguard-ai/commit/013dd8c557f2f9eff2480cd6c2baebb4f73057e6). A rodada final avaliou esse commit com as alterações locais da Etapa 6, incluindo a migration 0006.

Windows x64, Intel Core i5-4690 com quatro processadores lógicos, Python 3.12.14, PostgreSQL local 18.6, Node.js 24.22.1, Next.js 16.4.6 e Chromium headless. A suíte usou um PostgreSQL descartável. O navegador usou Next.js e FastAPI locais com uma base SQLite separada e o seed de fusão. O banco principal ficou fora dos testes destrutivos.

## Resultados e evidências

| Verificação | Resultado |
| --- | --- |
| Linha de base PostgreSQL | 44 testes passaram |
| Rodada final PostgreSQL | 50 testes passaram em 12,98 s |
| Restrição de status em SQLite | 1 teste focado passou |
| Ruff, mypy, ESLint e TypeScript | Passaram |
| Build do Next.js | Passou com Webpack |
| Alembic no PostgreSQL descartável | Upgrade até head, sem diferenças no check e downgrade à base |
| Chromium com Playwright | Login, filtro de fusão, duas evidências, navegação ao prontuário e solicitação de reprocessamento |
| Docker Compose | Inspeção dos Dockerfiles e leitura estática do YAML com sete serviços. Execução pendente |
| Azure | Adaptadores testados com transporte controlado. Execução no serviço real pendente |

O cenário integrado verifica autenticação, cadastro, upload e leitura parcial autorizada de vídeo e áudio, dois operadores, MediaPipe real, persistência do relatório de vídeo, adaptadores Speech e Language, sinais vitais, duas versões de prescrição, sete registros manuais, detecção, fusão, alerta, revisão, resolução e reprocessamento com preservação da observação. As respostas Azure do teste e o WAV de um segundo são artefatos de teste. A pose usa um clipe de três segundos gerado a partir da imagem pública indicada no README.

Os testes de Azure cobrem formato de endpoint, autenticação rejeitada, indisponibilidade, limite de chamadas, erro de conexão, timeout, payload incompatível, locale pt-BR, timestamps e persistência de frases-chave e sentimento por respostas controladas. O fluxo padrão evita chamadas sem credenciais. O limite por gravação é 300 s e o worker tem até três tentativas. Chamadas repetidas podem consumir cota e gerar custos. A conta, região, faturamento e qualidade da transcrição real dependem da configuração externa.

## Falhas e ajustes

- O Alembic alertou que a recriação da tabela de alertas na migration 0005 omitia o CHECK sem nome em SQLite. A migration 0006 restaura a validação de status em inserções e atualizações no SQLite. O CHECK original continua em vigor no PostgreSQL.
- A suíte agora recusa um banco com tabelas existentes antes de migrar ou reverter. O SQLAlchemy oculta parâmetros vinculados nas mensagens que gera. Mensagens do servidor de banco ainda dependem da configuração dos seus logs.
- O download autenticado rejeita um caminho de armazenamento que seja um link simbólico. Os testes existentes e o cenário integrado verificam normalização de nomes enviados e isolamento por operador.
- A primeira consulta do Alembic apontou um banco local desatualizado. A verificação final foi repetida após aplicar a migration em um banco descartável. O Chromium padrão esperado pelo pacote local estava ausente e o teste final usou o executável instalado.
- O cliente de testes emitiu um aviso de depreciação de HTTPX. O SQLite ainda emite o aviso histórico da migration 0005 antes de aplicar a correção da 0006.

## Tempos observados

Uma rodada em loopback, sem carga de produção. Os tempos dos workers incluem a obtenção do trabalho disponível, o processamento e a persistência. A medição começa após o envio e não inclui espera na fila. A execução não isolou o tempo de inferência do custo de persistência.

| Operação | Entrada | Tempo |
| --- | --- | ---: |
| Worker de vídeo | 48 quadros, 3 s, 86.941 bytes | 1.029,64 ms |
| Worker de áudio | WAV de 1 s, 32.044 bytes, transporte controlado | 35,99 ms |
| Sinais vitais | 1 medição e 1 trabalho | 13,42 ms |
| Prescrições | 1 prescrição, 2 versões e 2 trabalhos | 23,10 ms |
| Movimentação | 7 registros e 7 trabalhos | 111,88 ms |
| Worker de fusão | 1 execução sobre o histórico sintético | 31,35 ms |
| Consulta autenticada da linha do tempo | Resposta da API local filtrada | 26,27 ms |
| Filtro e abertura de evidências no Chromium | Interface e proxy local | 278,72 ms |
| Disputa de fila | 4 threads para 1 trabalho | 48,13 ms |

A disputa retornou exatamente um trabalho. Esse caso verifica exclusão na obtenção de um trabalho. Capacidade sustentada com vários vídeos e áudios simultâneos ficou pendente. A medida do navegador começa após o login e termina quando a evidência aparece. Ela não mede o atraso do polling entre uma publicação nova e sua chegada à tela. A linha do tempo consulta a API a cada cinco segundos e o worker de fusão, quando ocioso, consulta a fila a cada dois segundos.

## Matriz de rastreabilidade

A matriz usa os requisitos funcionais do Tech Challenge descritos no escopo do projeto.

| Requisito | Módulo ou artefato | Evidência |
| --- | --- | --- |
| Operador e prontuário isolados | API de pacientes, sessão e armazenamento | test_api.py e test_validation.py |
| Processamento de vídeo e evidência técnica | Worker MediaPipe e relatório | test_video_geometry.py, test_video_inference.py e test_validation.py |
| Transcrição e linguagem Azure | Worker de áudio, adaptadores e relatório | test_audio.py e test_validation.py, com Azure real pendente |
| Limites, mudanças temporais e perfil multivariado | Anomalias de sinais vitais | test_anomalies.py, evaluation.py e test_validation.py |
| Evolução de prescrições | Revisões e regras de prescrição | test_anomalies.py e test_validation.py |
| Padrões de movimentação | Worker de anomalias e registros manuais | test_anomalies.py e test_validation.py |
| Associação entre modalidades, atraso e idempotência | Worker e API de fusão | test_fusion.py, scenarios.py e test_validation.py |
| Alertas, revisão e trilha | Central de alertas e AlertReview | test_fusion.py e test_validation.py |
| Monitoramento no dashboard e no prontuário | Linha do tempo Next.js e proxy | monitoring-smoke.mjs e test_validation.py |
| Execução reproduzível | Alembic, Dockerfiles, Compose e README | Upgrade, check, downgrade e inspeção estática |

## Limites e pendências

A referência de vídeo demonstra pose e cálculo de ângulos. Oclusão, enquadramento e projeção afetam a medição. Os testes geométricos exercitam assimetria e amplitude em sequências controladas. A qualidade de transcrição, o contexto e a negação permanecem limitações do áudio. As regras estruturadas usam valores demonstrativos e distinguem dados incompletos. Lacunas de movimentação representam falta de registros manuais. A fusão representa proximidade temporal, e suas janelas podem gerar agrupamentos falsos em históricos densos. Os experimentos sintéticos das Etapas 4 e 5 estão na arquitetura e caracterizam apenas os cenários rotulados.

O Docker estava indisponível. A inspeção verificou ordem de dependências, health checks de banco e API, portas em loopback, volumes persistentes, mídia somente leitura nos workers e políticas de reinício dos workers. O ciclo de vida dos containers, permissões reais dos volumes e reinício do conjunto precisam de execução no Docker. A validação Azure real requer chaves e recursos autorizados. Avaliação clínica e desempenho sob carga sustentada ficaram fora da evidência obtida.

## Reprodução

Use o [README](../README.md) para instalar dependências e obter os dois artefatos públicos do teste de vídeo. Configure POSE_MODEL_PATH, POSE_TEST_IMAGE e TEST_DATABASE_URL em um banco vazio e descartável. A partir de backend:

```sh
python -m pytest -q -s
python -m ruff check .
python -m mypy app
```

Para o Chromium, inicie a aplicação com o seed de fusão e o worker correspondentes. Instale Playwright no ambiente de testes, configure MEDGUARD_OPERATOR_KEY e execute node tests/monitoring-smoke.mjs a partir de frontend. O script aceita MEDGUARD_UI_URL, PLAYWRIGHT_MODULE e PLAYWRIGHT_CHROMIUM_EXECUTABLE.

Em uma instalação Docker, com o arquivo .env e o modelo de pose configurados:

```sh
docker compose config --quiet
docker compose up --build --wait
docker compose ps -a
docker compose exec backend alembic check
docker compose exec backend python -m app.services.fusion.scenarios --owner demo
docker compose restart video-worker audio-worker anomaly-worker fusion-worker
docker compose ps -a
```

Confira a persistência das ocorrências após o reinício e teste o áudio real com o procedimento do README. No modo sem Azure, o worker de áudio encerra normalmente e os uploads permanecem pendentes.

## Validação no Docker Desktop

Execução em 16 de novembro de 2026 no Windows, com WSL 3.0.1.0 e backend Linux WSL 2. Docker Desktop 4.99.0, Docker Engine e CLI 29.9.3, Compose v5.7.0 e PostgreSQL 17.12. O contexto desktop-linux respondeu a docker info. Antes da criação da pilha, o engine listou zero contêineres e volumes. O cluster PostgreSQL local anterior do workspace ficou fora da validação.

### Configuração e inicialização

O executável e o helper de credenciais do Docker Desktop estavam fora do PATH da sessão. A inclusão do diretório de binários na sessão permitiu baixar as imagens. O arquivo .env já tinha os quatro valores Azure. Foram acrescentados somente os dois valores locais ausentes para um PostgreSQL novo e um operador fictício. O arquivo existente e as credenciais Azure foram preservados. A API e o worker de áudio aceitaram as quatro variáveis dentro dos contêineres. A varredura dos logs não encontrou os valores das credenciais configuradas.

docker compose config --quiet passou. O PostgreSQL subiu sozinho e a consulta prévia mostrou um banco sem a tabela alembic_version. O backend aplicou as migrations até 0006. alembic current e alembic check confirmaram o head e a ausência de divergências. O build e a subida inicial das seis imagens da aplicação levaram 172,7 s, com o PostgreSQL já iniciado. O build de produção do Next.js passou dentro do Docker.

| Serviço | Estado final | Verificação |
| --- | --- | --- |
| db | Em execução, healthy | PostgreSQL 17.12, conexão interna e persistência após reinício |
| backend | Em execução, healthy | /api/health respondeu ok na porta 8000 e Alembic sem divergências |
| frontend | Em execução | Dashboard e relatórios abertos no Chromium na porta 3000 |
| video-worker | Em execução | MediaPipe real processou o clipe e persistiu o relatório |
| audio-worker | Em execução | Speech e Language reais concluíram o áudio fictício |
| anomaly-worker | Em execução | Um evento para cada modalidade de sinais vitais, prescrição e movimentação |
| fusion-worker | Em execução | Associação áudio e sinais vitais, alerta, revisão e reprocessamento |

Os sete contêineres terminaram com zero reinícios automáticos. Os health checks configurados de PostgreSQL e FastAPI ficaram saudáveis. O frontend e os workers foram verificados pelo fluxo funcional. Somente API e frontend expõem portas no host, ambas em loopback. Banco e mídia permanecem nos volumes tech4_db-data e tech4_uploads.

### Falha corrigida

O MediaPipe carregava o código Python, mas a primeira análise de vídeo falhou por falta de libEGL.so.1 e libGLESv2.so.2. O Dockerfile passou a instalar libegl1 e libgles2 no build de vídeo. O Compose aponta o cache do Matplotlib para um diretório gravável em /tmp. Após reconstruir somente video-worker, ldd não apontou dependências ausentes. O mesmo vídeo foi reenfileirado e concluiu, com 24 amostras e amplitudes de 1,2° e 2,2°. O clipe é uma referência estática de pose.

A correção do Azure validada anteriormente no host também foi usada no build. O adaptador agora aceita o domínio de recurso cognitiveservices.azure.com e o domínio regional api.cognitive.microsoft.com. Os testes de configuração cobrem ambos e rejeitam um sufixo fora da lista.

### Azure real e evidências ponta a ponta

O worker processou consulta.wav em uma tentativa, com uma chamada Speech e duas operações Language, todas HTTP 200. A API retornou a transcrição persistida. O áudio não foi reenviado ao retomar o teste de vídeo.

| Intervalo | Trecho reconhecido |
| --- | --- |
| 0,11–1,95 s | Estou com falta de ar. |
| 2,83–6,35 s | Hoje participei de uma consulta demonstrativa. |
| 7,23–9,15 s | Sinto muito cansaço. |

O Language retornou consulta demonstrativa, cansaço, falta e ar como frases-chave e classificou o sentimento do texto como negativo, com escore 0,89. O resultado pertence à fala fictícia de demonstração.

O teste cadastrou um prontuário fictício, fez uploads pela API via proxy do frontend, registrou FC de 125 bpm, alterou a dose fictícia de 10 para 20 mg e inseriu sete registros manuais de movimento. A associação entre áudio e sinais vitais foi verificada dentro da janela de 15 min. O alerta passou por revisão com nota e resolução. O reprocessamento manteve a ocorrência, o alerta e a nota, sem duplicar a ocorrência verificada.

Após reiniciar PostgreSQL e backend, as contagens permaneceram iguais para paciente, análises, eventos, alertas, revisões e uploads. O Chromium abriu novamente os relatórios, os players, a sobreposição do esqueleto, as fontes da associação e o indicador do dashboard. Os trabalhos concluídos e o armazenamento privado permaneceram acessíveis.

### Regressão e limites atuais

A primeira suíte Docker teve 47 testes aprovados e três falhas nas verificações com MediaPipe real, todas atribuídas à biblioteca nativa ausente. Com a imagem corrigida, passaram os 50 testes em 16,00 s, com um aviso de depreciação do cliente HTTPX. A suíte rodou em contêiner descartável de vídeo contra medguard_docker_qa, banco separado criado para testes. Ruff, mypy, ESLint, TypeScript, build de produção do frontend e Alembic check passaram. A validação Docker e a chamada real ao Azure ficam comprovadas para este ambiente com dados fictícios. A execução sob carga sustentada e a avaliação clínica permanecem fora do escopo verificado.

## Validação exploratória de vídeo com REHAB24-6

### Acervo e seleção

O diretório indicado (`D:\datasets\rehab24`) não estava disponível. A análise usou `videos.zip`, `Segmentation.csv` e `Segmentation.txt` em Downloads. O ZIP contém 130 vídeos distribuídos entre `Ex1` e `Ex6`. Em `Ex1` há 26 arquivos, com gravações das câmeras 17 e 18 a 30 fps. O CSV contém 1.072 repetições anotadas, das quais 178 são de `exercise_id = 1`: 90 corretas (`correctness = 1`) e 88 incorretas (`correctness = 0`). As 178 indicam `exercise_subtype = right arm`. A descrição oficial define Arm Abduction como elevação lateral do braço direito estendido. [REHAB24-6 no Zenodo](https://zenodo.org/records/13305826)

Antes da inferência, a seleção priorizou pares de uma repetição correta e uma incorreta na mesma gravação, com a câmera 17 frontal, sem outra pessoa visível nessa câmera e com `mocap_erroneous = 0`. Foram usados os três primeiros participantes elegíveis em ordem numérica e a primeira anotação de cada classe que satisfazia os critérios nas gravações selecionadas. O par compartilha o participante, o enquadramento e a condição de iluminação. A amostra é de conveniência e contém três participantes e seis repetições.

Os originais foram lidos a partir de Downloads. Somente os três membros selecionados foram extraídos para o cache local ignorado pelo Git. Seus CRC32 no ZIP são `99bec477` (PM_012), `340c1927` (PM_023) e `a48b7865` (PM_032). O SHA-256 do CSV utilizado é `72c70bc7e56eafb132452a850f7a56d21c3cb4a602bab1e98370f9b606567100`.

### Método e compatibilidade

Cada repetição foi recortada de `Ex1/<video_id>-Camera17-30fps.mp4` pelos índices de quadros do CSV, com limites inclusivos. Foram mantidos 1.920 × 1.080 pixels e 30 fps, com recodificação H.264 e conferência da contagem de quadros após a recodificação. O TXT define os campos inicial e final, mas não informa a base dos índices. A análise principal interpretou o primeiro quadro do vídeo como índice zero. Uma segunda execução deslocou ambos os limites em um quadro para trás para verificar a sensibilidade à interpretação com base um.

A execução chamou diretamente `MediaPipeVideo.analyze` do backend (commit `2e3c256`), com PyAV 18.1.0 e o modelo Pose Landmarker Lite local, identificado pelo motor como `pose-v1/mp0.10.35/59929e1d1ee9`. A análise usou o exercício `lateral_arm_raise` a 8 Hz e os parâmetros padrão, com visibilidade mínima de 0,60, cobertura mínima de 70%, observação mínima de 2 s, amplitude mínima de 70° e diferença bilateral de 20° por pelo menos 0,5 s para registrar um intervalo de assimetria. A amplitude (ROM) é a diferença entre o máximo e o mínimo do ângulo estimado do ombro nas amostras válidas. O motor usa os pontos 3D do quadril, ombro e cotovelo do mesmo lado.

O protocolo unilateral permite examinar a amplitude estimada do ombro direito. A baixa amplitude do braço esquerdo em repouso e a diferença entre os braços são esperadas pelo protocolo. Os intervalos bilaterais e os intervalos de amplitude reduzida no braço esquerdo foram mantidos na saída bruta para auditar o comportamento do motor. Ficaram fora da interpretação de anomalias. O experimento rodou sem enfileiramento, persistência ou emissão de alertas no sistema.

### Resultados observados

A cobertura angular foi de 100% em ambos os braços nas seis repetições. Os números de quadros na tabela são os do CSV. Os tempos medem apenas a chamada local ao analisador, incluindo a inicialização do detector em cada chamada e excluindo extração e recorte. A primeira chamada ocorreu com o processo recém-iniciado.

| Vídeo | Participante | Repetição | Quadros | Rótulo do dataset | Amostras | ROM direita | ROM esquerda | Análise |
| --- | ---: | ---: | --- | --- | ---: | ---: | ---: | ---: |
| PM_012 | 2 | 1 | 170–360 | Correta | 51 | 94,5° | 7,4° | 5,72 s |
| PM_012 | 2 | 7 | 1826–1935 | Incorreta | 30 | 118,4° | 6,6° | 1,16 s |
| PM_023 | 3 | 1 | 35–175 | Correta | 38 | 108,9° | 10,1° | 1,45 s |
| PM_023 | 3 | 6 | 905–1037 | Incorreta | 36 | 110,4° | 11,5° | 1,43 s |
| PM_032 | 4 | 1 | 90–179 | Correta | 24 | 87,0° | 8,2° | 0,94 s |
| PM_032 | 4 | 7 | 655–795 | Incorreta | 38 | 128,4° | 11,8° | 1,60 s |

A ROM direita ficou entre 87,0° e 108,9° nas repetições corretas e entre 110,4° e 128,4° nas incorretas. Em cada par, a repetição incorreta apresentou maior amplitude estimada. Os seis valores ficaram acima do limite mínimo de 70°. O motor registrou um intervalo de diferença bilateral e um de amplitude reduzida à esquerda em cada recorte, inclusive nos três corretos. Nos doze recortes, contando os seis deslocados, o campo `alert` ficou verdadeiro nesses intervalos brutos. O deslocamento em um quadro alterou a ROM direita em até 3,6°, com a mesma cobertura, a mesma ordem dentro de cada par e os mesmos tipos de intervalo.

### Alcance, evidências e regressão

O rótulo `correctness` descreve a execução como um todo. As anotações disponíveis deixam em aberto o motivo das execuções incorretas e não fornecem ângulos de referência nem rótulos de amplitude reduzida ou assimetria. Por isso, a comparação foi descritiva e não gerou matriz de confusão, precisão, recall, F1 ou erro angular. A diferença observada entre os grupos nesta amostra pequena, frontal e de conveniência não permite definir um corte de correção. A cobertura mede quantas amostras atenderam aos critérios internos de qualidade, sem estimar a exatidão angular. Outras vistas, comparação com parâmetros de captura de movimento e avaliação clínica ficaram fora desta execução.

O roteiro executado (`run.py`), os resultados agregados das duas convenções de índice (`results.json`), o log e os recortes ficaram em `.cache/rehab24-validation/`, ignorado pelo Git. Para reproduzir neste workspace, use os arquivos em Downloads e, na raiz do repositório, execute `$env:PYTHONPATH = 'backend'; .venv/Scripts/python.exe .cache/rehab24-validation/run.py` no PowerShell. Os parâmetros do produto foram preservados. A suíte de regressão do backend obteve **50 testes aprovados** em 17,52 s, com um aviso de depreciação do cliente de testes do Starlette. A execução usou o Docker, um banco PostgreSQL descartável separado e a imagem pública de pose já usada nos testes, mantida separada do REHAB24-6.

## Validação com vídeos reais de fisioterapia — REHAB24-6

O REHAB24-6 v1 reúne 65 gravações de dez voluntários em duas câmeras sincronizadas a 30 Hz e 1.072 repetições de seis exercícios. As gravações foram orientadas por fisioterapeuta em laboratório. A licença restringe o uso à pesquisa acadêmica ou não comercial por organizações sem fins lucrativos e exige citar o artigo de Černek, Sedmidubsky e Budikova (SISAP 2024) em publicações que usem os dados. As mídias e anotações permanecem locais. [Registro, licença e referência](https://zenodo.org/records/13305826)

O protocolo Arm Abduction (Ex1) consiste em elevar lateralmente o braço direito. Mantivemos os seis recortes anteriores e acrescentamos os três próximos participantes elegíveis em ordem numérica, usando o primeiro par disponível por gravação com câmera 17 frontal, sem outra pessoa visível e com marcadores sem erro indicado. A mesma gravação controla enquadramento e iluminação dentro de cada par. Foram seis participantes e 12 repetições únicas, seis por classe. A seleção ocorreu antes de observar os novos resultados. Os seis recortes originais também foram repetidos com ambos os limites deslocados em um quadro para testar a convenção de índices.

O pré-processamento manteve H.264, 1.920 × 1.080 e 30 fps com cortes inclusivos. O MediaPipe Pose Landmarker Lite estimou a pose a 8 Hz. A versão unilateral foi `pose-v2-uni/mp0.10.35/59929e1d1ee9`. O ângulo 3D é medido entre ombro–quadril e ombro–cotovelo. A projeção 2D serve à sobreposição e integra o filtro de confiança. A configuração exige confiança mínima de 0,60 nos pontos necessários, 70% de amostras válidas e 2 s de observação contínua. A segmentação procura subida de pelo menos 20°, pico e retorno a até 15° do início, com cada fase de pelo menos 0,25 s. Esses limiares são heurísticas de segmentação para separar oscilações pequenas de ciclos completos. Não foi configurado um limite de amplitude para classificar desvios. Lacunas de confiança interrompem a segmentação e ângulos indisponíveis ficam ausentes.

| Vídeo | Repetição | Quadros | Rótulo de execução | Amostras válidas | ROM do recorte | ROM do ciclo | Pico (s) | Análise (s) |
| --- | ---: | --- | --- | ---: | ---: | ---: | ---: | ---: |
| PM_012 | 1 | 170–360 | Correta | 51 | 94,5° | 92,4° | 2,90 | 1,94 |
| PM_012 | 7 | 1826–1935 | Incorreta | 30 | 118,4° | 116,2° | 1,40 | 1,21 |
| PM_023 | 1 | 35–175 | Correta | 38 | 108,9° | 106,7° | 3,00 | 1,52 |
| PM_023 | 6 | 905–1037 | Incorreta | 36 | 110,4° | 109,4° | 2,77 | 1,37 |
| PM_032 | 1 | 90–179 | Correta | 24 | 87,0° | 83,6° | 1,27 | 0,99 |
| PM_032 | 7 | 655–795 | Incorreta | 38 | 128,4° | 124,3° | 2,13 | 1,42 |
| PM_039 | 2 | 225–370 | Correta | 39 | 111,4° | 105,9° | 2,40 | 1,46 |
| PM_039 | 1 | 95–190 | Incorreta | 26 | 64,9° | 64,9° | 1,90 | 1,06 |
| PM_122 | 1 | 85–240 | Correta | 42 | 139,0° | 138,6° | 2,13 | 1,51 |
| PM_122 | 8 | 1331–1480 | Incorreta | 40 | 114,8° | 114,1° | 2,40 | 1,48 |
| PM_109 | 1 | 185–500 | Correta | 85 | 101,3° | 100,8° | 6,13 | 2,88 |
| PM_109 | 7 | 2021–2235 | Incorreta | 58 | 101,9° | 101,9° | 4,00 | 2,04 |

A primeira linha do gráfico mostra as repetições corretas e a segunda as incorretas, com a amplitude segmentada por gravação.

```mermaid
xychart-beta
    title "Amplitude estimada por repetição"
    x-axis ["PM_012", "PM_023", "PM_032", "PM_039", "PM_122", "PM_109"]
    y-axis "Graus" 0 --> 150
    line [92.4, 106.7, 83.6, 105.9, 138.6, 100.8]
    line [116.2, 109.4, 124.3, 64.9, 114.1, 101.9]
```

Nas seis repetições originais e nos seis cortes deslocados, a nova execução bilateral reproduziu exatamente cobertura, amplitudes, intervalos e contagem de amostras do experimento anterior. A amplitude unilateral do recorte coincidiu com a amplitude bilateral direita nos seis recortes originais. Na análise unilateral, os 12 recortes principais totalizaram 507 amostras angulares direitas, com 100% de cobertura, um ciclo por recorte, zero intervalos de assimetria e zero resultados inconclusivos. Em todos os recortes segmentados, o pico ocorreu entre o início e o retorno. Nos seis recortes deslocados, a contagem permaneceu igual, com variação máxima de 3,6° na amplitude do recorte e 1,5° na amplitude do ciclo. A mediana do processamento local foi 1,47 s por recorte, entre 0,99 s e 2,88 s.

A correspondência de um ciclo por recorte verifica a contagem em janelas previamente anotadas. A avaliação deixa em aberto a contagem em sessões longas sem segmentação prévia e o erro de início, pico ou fim em relação a um padrão independente. A câmera frontal e a seleção sem oclusão anotada limitam a generalização. A sobreposição 2D e a profundidade inferida de uma vista sofrem com oclusão, perspectiva e movimentos fora do plano. O rótulo global de execução não indica amplitude insuficiente, assimetria ou qualidade de landmarks. A amostra ampliada tem sobreposição entre grupos. Não foram calculados precisão, recall, F1, matriz de confusão ou erro angular contra captura de movimento. Os valores são medidas de engenharia e não sustentam classificação clínica.

Os resultados desta seção usam vídeos reais de pesquisa, separados da imagem estática e das séries sintéticas dos testes automatizados. O cache local de validação contém a reexecução e as séries angulares, fora do controle de versão.

### Reprodução e verificações de software

Na raiz do repositório, com as dependências de vídeo e o modelo Lite instalados, execute no PowerShell:

```powershell
$env:PYTHONPATH = 'backend'
.venv/Scripts/python.exe datasets/evaluate_rehab24.py "$env:USERPROFILE/Downloads"
```

O avaliador seleciona os recortes, roda os dois modos para a amostra inicial e o modo unilateral para a extensão, e escreve as séries e relatórios em `.cache/rehab24-validation/reproduction/`.

A linha de base em PostgreSQL teve 50 testes aprovados. A regressão final teve **59 aprovados** em 19,90 s no Docker com PostgreSQL isolado, com um aviso de depreciação do cliente HTTP. Ruff, mypy, ESLint, TypeScript e build de produção Next.js passaram. O Compose subiu os sete serviços sobre os volumes existentes. Alembic apontou `0007 (head)` e ausência de novas operações. O Chromium confirmou upload unilateral, cobertura, vídeo com esqueleto e navegação pelo ciclo. Também abriu o relatório bilateral anterior, o áudio Azure já persistido, as evidências de fusão e os indicadores do dashboard.

## Auditoria final de execução

A suíte Pytest obteve **59 aprovações em 15,49 s** na imagem do worker de vídeo usando PostgreSQL isolado e a imagem pública de teste do MediaPipe. Houve um aviso de depreciação do cliente HTTP do Starlette. Ruff, mypy, ESLint e TypeScript passaram. O build Docker do frontend passou com cache. Uma execução separada de Next.js com Webpack recompilou a aplicação, passou pela verificação de tipos e gerou as páginas de produção. `docker compose config --quiet`, `docker compose up -d --no-build --wait`, `alembic current` e `alembic check` passaram, com a revisão `0007 (head)` e sem novas operações.

PostgreSQL e FastAPI reportaram `healthy`. Next.js e os workers de vídeo, áudio, anomalias e fusão permaneceram em execução. A inspeção retornou zero reinícios para os sete contêineres. Consultas ao banco de demonstração confirmaram que o vídeo unilateral, a análise Azure, os alertas e o histórico continuavam acessíveis. A validação de persistência após reinício está na rodada anterior descrita neste relatório.

O Chromium a 1440 × 900 abriu o dashboard com gráficos renderizados, o relatório unilateral com esqueleto e navegação por repetição, a consulta Azure persistida, a tela de anomalias com o prontuário ANOM-anomaly, duas origens da associação em FUS-coincident e a central de alertas. Os seeds idempotentes de anomalias e fusão deixaram esses exemplos disponíveis para a gravação. A API retornou HTTP 401 sem autenticação. A rodada reaproveitou a resposta Azure existente e não realizou novas chamadas ao serviço.

A revisão de segurança examinou oito commits alcançáveis pelas referências locais antes da revisão documental. A busca não encontrou os valores vigentes das chaves Azure, da senha PostgreSQL ou das chaves de operador, nem padrões consultados de tokens GitHub, chaves privadas e identificadores AWS. Também não encontrou caminhos reservados de mídia, `.env`, bancos ou caches no histórico verificado. A busca foi limitada aos padrões e referências examinados. A API do GitHub confirmou visibilidade privada e `main` como branch padrão.
