# MedGuard AI

Plataforma demonstrativa de monitoramento clínico multimodal para o Tech Challenge Fase 4 da Pós-Tech FIAP — IA para Devs. O painel gerencia pacientes fictícios, recebe mídia em volume privado e analisa vídeos demonstrativos de fisioterapia com inferência local.

## Executar com Docker Compose

Requisitos são Docker Desktop ou Docker Engine com o plugin Compose e acesso aos registros de imagens e dependências durante o primeiro build.

1. Copie `.env.example` para `.env`.
2. Preencha `POSTGRES_PASSWORD` com uma senha aleatória alfanumérica. O Compose interpola a senha na URL do PostgreSQL.
3. Defina `DEMO_OPERATORS` com um objeto JSON que mapeie chaves aleatórias de pelo menos 24 caracteres para nomes de operador. Use `demo` como nome para executar o seed abaixo. Em PowerShell, gere valores assim:

   ```powershell
   [Convert]::ToHexString([Security.Cryptography.RandomNumberGenerator]::GetBytes(24))
   ```

   O exemplo acima usa PowerShell 7. Em outros shells, use `openssl rand -hex 24`. Gere um valor separado para a senha do banco e para cada chave. O formato da variável em `.env` é `DEMO_OPERATORS='{"<chave-gerada>":"demo"}'`.

4. Salve o [modelo público Pose Landmarker Lite](https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/1/pose_landmarker_lite.task) em `models/pose_landmarker_lite.task` na raiz. O SHA-256 esperado é `59929e1d1ee95287735ddd833b19cf4ac46d29bc7afddbbf6753c459690d574a`. Suba a aplicação e acompanhe o worker.

   ```sh
   docker compose up --build -d
   docker compose logs backend video-worker
   curl http://127.0.0.1:8000/api/health
   ```

5. Popule o banco com uma data de referência recente para preencher o gráfico dos últimos 14 dias.

   ```sh
   docker compose exec backend python -m app.seed --owner demo --reference-date 2026-11-13
   ```

   Troque a data de exemplo pela data atual em formato `AAAA-MM-DD`. Para o mesmo operador e data, um banco vazio recebe os mesmos UUIDs e valores. Repetir o seed preserva os registros já inseridos e as revisões feitas no painel. O seed cria 12 pacientes, 84 medições, 12 prescrições, seis eventos e seis alertas. O indicador de análises concluídas começa em zero.

6. Abra [MedGuard AI](http://127.0.0.1:3000) e entre com a chave do operador. A chave fica em memória durante a sessão do frontend e deve ser informada ao recarregar. A [documentação OpenAPI](http://127.0.0.1:8000/docs) aceita a mesma chave no botão **Authorize**.

| Variável | Finalidade |
| --- | --- |
| `POSTGRES_PASSWORD` | Senha do PostgreSQL, usada pelo Compose |
| `DEMO_OPERATORS` | JSON de chaves privadas e identificadores dos operadores |
| `MAX_UPLOAD_BYTES` | Limite por arquivo, padrão de 25 MiB |
| `DATABASE_URL` | DSN SQLAlchemy `postgresql+psycopg://...`, montado pelo Compose |
| `UPLOAD_DIR` | Caminho privado do backend, montado em volume pelo Compose |
| `POSE_MODEL_PATH` | Arquivo local do modelo, montado em modo somente leitura pelo Compose |
| `VIDEO_REFERENCES` | JSON opcional com referências por exercício |
| `BACKEND_URL` | URL interna da API usada pelo proxy do Next.js |

`docker compose down` encerra os serviços e preserva os volumes.

### Docker Desktop no Windows

Se o Docker Desktop foi instalado apenas para o usuário atual, abra o aplicativo, aguarde o engine Linux e confira se docker.exe e docker-credential-desktop.exe estão no PATH da sessão. Em uma instalação em %LOCALAPPDATA%/Programs/DockerDesktop, estes comandos resolvem o caminho sem alterar o PATH do sistema.

```powershell
$dockerBin = Join-Path $env:LOCALAPPDATA 'Programs/DockerDesktop/resources/bin'
$env:Path = "$dockerBin;$env:Path"
docker info
docker compose config --quiet
docker compose up --build -d --wait
docker compose ps
docker compose exec backend alembic current
docker compose exec backend alembic check
```

Mantenha as credenciais Azure existentes no .env e configure POSTGRES_PASSWORD e DEMO_OPERATORS se estiverem ausentes em um ambiente novo. Em uma instalação com banco existente, use a senha já associada ao volume. A inicialização do backend aplica migrations pendentes. Os volumes de banco e uploads devem ser preservados. Consulte o [relatório de validação](docs/validation-report.md) para o resultado da execução.

## Arquitetura e arquivos

- `frontend/src/app` contém as rotas Next.js. `features` reúne fluxos de tela. `components` contém o layout e o botão no padrão shadcn/ui. `hooks`, `lib` e `types` compartilham o acesso à API, formatação e tipos.
- `backend/app/main.py` expõe FastAPI e OpenAPI. `api`, `schemas` e `repositories` implementam rotas, validações Pydantic e consultas escopadas. `models`, `db` e `alembic` mantêm o schema SQLAlchemy 2 e as migrations PostgreSQL.
- `backend/app/services` implementa o recebimento de mídia e define os contratos dos módulos futuros. `backend/tests` cobre a API usando Pytest.
- `datasets` e `notebooks` documentam o uso de dados sintéticos. A [arquitetura](docs/architecture.md) detalha limites e contratos.

A UI usa TypeScript, Tailwind CSS, shadcn/ui, Lucide, Recharts, React Hook Form e Zod.

## API REST

Todas as rotas de dados usam `Authorization: Bearer <chave>`. Listagens aceitam `offset` e `limit` e retornam `items`, `total`, `offset` e `limit`. Erros retornam `error.message` e `error.fields`.

| Método | Rota sob `/api` | Filtros ou finalidade |
| --- | --- | --- |
| GET | `/health` | Verifica o banco |
| GET | `/dashboard/summary` | Indicadores, médias diárias, eventos e pacientes |
| GET, POST | `/patients` | `q`, `monitoring` para GET |
| GET, PATCH | `/patients/{id}` | Prontuário e até 25 registros por histórico |
| POST | `/uploads/video`, `/uploads/audio` | Multipart com `patient_id` e `file`. Vídeo também aceita `exercise` |
| GET | `/uploads/{id}`, `/uploads/{id}/download` | Metadados e download autenticado |
| GET | `/analyses`, `/analyses/{id}` | Lista aceita `patient_id`, `modality` |
| GET | `/analyses/{id}/audio-report` | Transcrição, frases-chave, sentimento e características acústicas |
| GET | `/analyses/{id}/video-report` | Relatório, esqueleto, séries e intervalos de vídeo concluído |
| POST | `/analyses/{id}/requeue` | Reenvia falha de áudio ou vídeo, ou classifica upload antigo com `exercise` |
| GET, POST | `/patients/{id}/vitals` | Histórico e registro de sinais |
| GET, POST | `/patients/{id}/prescriptions` | Histórico e registro de prescrições |
| POST | `/patients/{id}/movements` | Registro de movimentação sintética |
| GET | `/events` | `patient_id`, `modality` |
| GET | `/alerts`, `/alerts/{id}` | Lista aceita `patient_id`, `severity`, `status` |
| PATCH | `/alerts/{id}` | `status`, `note` |
| GET | `/integrations/status` | Estado demonstrativo e limite de upload |

## Verificações

```sh
docker compose exec backend python -m pytest -q -p no:cacheprovider
docker compose exec backend python -m ruff check --no-cache .
docker compose exec backend python -m mypy --no-incremental --cache-dir /dev/null app
docker compose run --rm frontend pnpm lint
docker compose run --rm frontend pnpm typecheck --incremental false
docker compose build frontend
```

A suíte usa SQLite temporário por padrão. Para verificar PostgreSQL, aponte `TEST_DATABASE_URL` para **um banco de testes vazio e descartável**. A suíte aplica e reverte as migrations para cada teste. Para verificar o banco da aplicação sem alterar dados, execute `docker compose exec backend alembic check`.

## Analisar vídeo

Abra **Análise de vídeo**, escolha o paciente fictício e selecione o exercício. Envie um MP4 ou WebM de demonstração com uma pessoa e as articulações relevantes visíveis. O limite padrão é 25 MiB, com até 120 s, cada lado da imagem limitado a 1920 pixels e até 2.073.600 pixels por quadro. Para reprodução no navegador, prefira MP4 com H.264 ou WebM com VP8/VP9 e duração gravada no contêiner.

O histórico mostra progresso e tentativas. Abra o relatório concluído para consultar amplitudes, comparar os lados, ver o esqueleto sobre o vídeo e navegar até um intervalo. Um vídeo pendente da Etapa 1 precisa da seleção manual do exercício. Uma falha pode voltar à fila. As análises concluídas preservam seu relatório e a revisão dos alertas.

Para executar sem Docker, use Python 3.12 e PostgreSQL. A partir de `backend/`, ative um ambiente virtual, execute `pip install -r requirements-dev.txt -r requirements-video.txt` e configure `DATABASE_URL`, `DEMO_OPERATORS`, `UPLOAD_DIR` e `POSE_MODEL_PATH`. Execute `alembic upgrade head`, rode `uvicorn app.main:app` e `python -m app.services.video.worker` em terminais separados com as mesmas variáveis. No frontend, execute `pnpm install --frozen-lockfile` e `pnpm dev`. O worker é local e usa o PostgreSQL existente como fila.

Para rodar testes de inferência, configure `POSE_MODEL_PATH`. Para o teste positivo, configure também `POSE_TEST_IMAGE` com a [imagem pública de teste do MediaPipe](https://storage.googleapis.com/mediapipe-assets/pose.jpg). O teste cria um vídeo curto a partir dessa imagem. Rode `python -m pytest -m inference` após instalar os requisitos de vídeo. Sem as variáveis aplicáveis, os testes de inferência são marcados como ignorados. Use `TEST_DATABASE_URL` para verificar a persistência em um banco PostgreSQL descartável. Use `python -m pytest -m "not inference"` para geometria, fila e regressões da API.

Os valores são referências técnicas ajustáveis, sem uso diagnóstico. Ainda não há amostras de exercícios rotuladas suficientes para estimar precisão, recall e F1. A [arquitetura](docs/architecture.md) descreve o cálculo, os limites e os casos inconclusivos.

O formulário de vídeo aceita os modos **Bilateral** e **Unilateral**. No unilateral, escolha direito ou esquerdo. O relatório mostra somente a série do membro ativo e os ciclos detectados. Para configurar protocolos independentes, use `VIDEO_UNILATERAL_REFERENCES` no formato de objeto por exercício e lado, por exemplo `{"lateral_arm_raise":{"right":{"min_coverage":0.75}}}`. Para habilitar a comparação de amplitude de um ciclo, indique conjuntamente `minimum_rom` (graus) e `source` (origem do protocolo). A configuração padrão mede sem emitir alertas de amplitude unilateral. [Detalhes experimentais](docs/validation-report.md#validação-com-vídeos-reais-de-fisioterapia--rehab24-6)

## Analisar áudio

Crie recursos Azure AI Speech com Fast Transcription disponível e Azure AI Language com análise de sentimentos e frases-chave. Configure as quatro variáveis de .env.example para os endpoints HTTPS de cada recurso e as respectivas chaves. Use endpoints de recurso em cognitiveservices.azure.com ou endpoints regionais api.cognitive.microsoft.com. Reinicie o backend e o worker de áudio após alterar as variáveis.

Envie WAV, MP3 ou M4A de uma consulta fictícia, com até 300 segundos e dentro de MAX_UPLOAD_BYTES. O Azure Speech recebe um WAV convertido localmente e o Language recebe texto em português. Esses serviços podem cobrar pela duração transcrita e pela quantidade de documentos analisados. Tentativas podem consumir a cota novamente. Consulte o preço e os limites dos seus recursos.

Para execução local, instale as dependências com `pip install -r requirements-dev.txt`. Aplique as migrations com `alembic upgrade head`. Execute `python -m app.services.audio.worker` com DATABASE_URL, UPLOAD_DIR e as quatro variáveis Azure da API. Sem os recursos configurados, a fila preserva os uploads pendentes e o histórico permanece disponível.

Rode `python -m pytest tests/test_audio.py` para testar decodificação local, transporte HTTP controlado, falhas, acesso e persistência. Para validar com os serviços Azure, abra **Análise de áudio**, envie uma gravação fictícia em português, aguarde o status concluído e confira o relatório, os timestamps e a atividade no painel.

As métricas acústicas descrevem a gravação. A análise de sentimento descreve texto reconhecido. Os alertas criam itens de revisão técnica com base em frases configuradas e confiança de transcrição. Consulte as regras e limitações na [arquitetura](docs/architecture.md).

## Anomalias em registros estruturados

O Compose inicia `anomaly-worker`. Em execução local, após `alembic upgrade head`, execute `python -m app.services.anomalies.worker` em outro terminal com a mesma DATABASE_URL da API. Os cadastros e revisões enfileiram análises. A tela **Anomalias clínicas** oferece execução manual por prontuário e modalidade, inclusive para dados anteriores à Etapa 4.

Para criar dois prontuários demonstrativos, configure MEDGUARD_OPERATOR_KEY no terminal e execute a partir de backend:

```sh
python -m app.services.anomalies.seed --url http://127.0.0.1:8000
python -m app.services.anomalies.evaluation
```

Abra os prontuários ANOM-normal e ANOM-anomaly. O segundo contém uma frequência cardíaca de 125 bpm, uma mudança demonstrativa de 10 para 20 mg e uma lacuna de dois dias sem registros manuais. Consulte as detecções e acesse a Central de alertas para revisar, anotar e resolver. A opção **Executar análise** reaplica as regras sem duplicar eventos da mesma versão. A carga pula prontuários já existentes. Use um ambiente demonstrativo vazio para repetir a carga completa.

As rotas GET e POST em /api/patients/{id}/anomalies/{modality} consultam e enfileiram análises. O sufixo /events retorna as detecções. PUT em /api/patients/{id}/prescriptions/{prescription_id} registra uma nova versão quando há alterações. Use o filtro modality na central de alertas. ANOMALY_RULES aceita um objeto JSON com os parâmetros documentados em [Arquitetura](docs/architecture.md).

## Monitoramento integrado

A linha do tempo aparece na visão geral e no prontuário. Filtre por paciente, modalidade, severidade e intervalo em UTC. Abra **Evidências da associação** para consultar a regra, os eventos de origem e a revisão. A lista e os detalhes atualizam a cada cinco segundos.

O Compose inicia fusion-worker. Para executar localmente, aplique alembic upgrade head e rode python -m app.services.fusion.worker com a mesma DATABASE_URL. A fila é consultada a cada dois segundos quando ociosa. O botão **Reprocessar** reavalia os eventos existentes do paciente, inclusive os anteriores à instalação da Etapa 5.

Para reproduzir a ocorrência e a avaliação, execute a partir de backend com os operadores demonstrativos configurados:

```sh
python -m app.services.fusion.scenarios --owner demo
python -m app.services.fusion.scenarios
```

Abra o prontuário **FUS-coincident** e filtre por **Fusão multimodal**. Abra as evidências e navegue para a revisão na Central de alertas. Registre uma nota, resolva o alerta e use **Reprocessar** no prontuário. A ocorrência e a revisão mantêm os seus identificadores. Os prontuários FUS-isolated, FUS-distant, FUS-isolated-patient, FUS-duplicate, FUS-insufficient e FUS-late ilustram os demais cenários sintéticos.

As rotas estão sob /api/monitoring. GET /timeline consulta eventos e revisões, GET /occurrences/{id} retorna as fontes e POST /patients/{id}/reprocess enfileira uma nova análise. PATCH /api/alerts/{id} mantém o fluxo de revisão.

## Validação integrada

O [relatório técnico de validação](docs/validation-report.md) reúne a matriz de rastreabilidade, os resultados, a reprodução com PostgreSQL e Chromium e a verificação com Docker e Azure real.

## Entrega acadêmica

- [Relatório técnico e matriz de rastreabilidade](docs/technical-report.md)
- [Roteiro de demonstração e geração de mídia](docs/demonstration.md)
- [Checklist e links da entrega](docs/delivery-checklist.md)
- [Índice de evidências e matriz do enunciado](docs/evidence-index.md)
- [Instruções de submissão e acesso da banca](docs/submission-instructions.md)
