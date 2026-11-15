# Relatório de validação do MedGuard AI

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
