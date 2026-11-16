# Checklist da entrega acadêmica

| Item | Estado | Evidência ou ação restante |
| --- | --- | --- |
| Código-fonte das Etapas 1–6 e documentação da Etapa 7 | Publicados em repositório privado | [GitHub · main](https://github.com/BMatheus1/medguard-ai/tree/main) e [commit f1e516b](https://github.com/BMatheus1/medguard-ai/commit/f1e516bb589f68037d507c5bd167230de5c3c672) |
| Acesso da banca | Pendente | Verificar as permissões com a conta que será usada na avaliação |
| Instalação | Instruções disponíveis | [README](../README.md) |
| Requisitos e entregáveis obrigatórios | Rastreabilidade documentada | [Matriz no relatório técnico](technical-report.md#6-evidências-e-rastreabilidade). A conferência literal depende do PDF original, ausente no workspace |
| Relatório técnico | Disponível | [Relatório acadêmico](technical-report.md) |
| Dados e exemplos | Preparados para ensaio local | [Roteiro técnico](demonstration.md), [dados](../datasets/README.md) e scripts de mídia |
| Testes e evidências | 50 testes em PostgreSQL na Etapa 8 | [Relatório da Etapa 6](validation-report.md) e revisão de apresentação abaixo |
| Azure Speech e Language | Chamada real validada com áudio fictício | Preparar o relatório para a apresentação |
| Docker Compose | Pilha validada com persistência | Confirmar serviços no ensaio |
| Roteiro e checklist de gravação | Disponíveis no workspace | [Roteiro de 14 minutos](final-presentation-script.md) e [preparação](recording-checklist.md) |
| Vídeo de apresentação | Pendente | Gravar, publicar e conferir duração e acesso |
| Links finais | Parciais | Adicionar link do vídeo e da submissão, quando disponíveis |

## Revisão da apresentação

A rodada no PostgreSQL descartável passou com 50 testes em 18,52 s. O Ruff também passou para o gerador de vídeo. A revisão no Chromium usou os prontuários sintéticos e um banco SQLite isolado. Foram conferidos dashboard, navegação, gráficos, reprodução de vídeo e áudio, sobreposição de esqueleto, as três modalidades de anomalias e a central de alertas, incluindo a mudança para Em revisão, o registro de observação e a resolução. A revisão usou 1440 × 900 em desktop e conferiu dashboard e central também em 390 × 844. Uma indisponibilidade controlada confirmou o estado de carregamento, a mensagem de erro e a repetição da consulta.

Para vídeo, mostre o recorte unilateral e a navegação por repetição. Para áudio, mostre o relatório persistido da consulta fictícia processada pelo Azure. Identifique os eventos do seed da fusão como sintéticos.

## Atualização da validação acadêmica

- [x] Docker Compose e Azure Speech e Language verificados com chamada real e áudio fictício. [Evidências](validation-report.md#validação-no-docker-desktop)
- [x] Análise unilateral avaliada com 12 repetições reais do REHAB24-6. [Procedimento e limitações](validation-report.md#validação-com-vídeos-reais-de-fisioterapia--rehab24-6)
- [ ] Ensaiar a apresentação de 14 minutos, incluindo o recorte unilateral e a atribuição do dataset. [Roteiro final](final-presentation-script.md)
- [ ] Gravar o vídeo e conferir o link final com as permissões da banca.
