# Dados sintéticos

Os registros estruturados são gerados por `backend/app/seed.py`. Para testar uploads, use clipes próprios de demonstração, sem dados de pacientes.

## Demonstração acadêmica

O [roteiro](../docs/demonstration.md) usa os geradores de anomalias e fusão do backend. Os scripts prepare-video-demo.py e prepare-audio-demo.ps1 geram um MP4 de pose derivado da imagem pública MediaPipe e uma fala fictícia em português brasileiro. Os arquivos gerados ficam em .cache/demo-academica. A imagem de referência e o áudio de demonstração servem a finalidades diferentes dos dados rotulados usados para calcular as métricas sintéticas.
