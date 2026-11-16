# Instruções de submissão à FIAP

O enunciado oficial da Fase 4, p. 4, pede o código e o relatório técnico no repositório Git e um vídeo de até 15 minutos no YouTube ou Vimeo, público ou não listado. A exigência de visibilidade se refere ao vídeo. O enunciado consultado não pede repositório público.

| Campo | Entregável |
| --- | --- |
| Código | [BMatheus1/medguard-ai · main](https://github.com/BMatheus1/medguard-ai/tree/main), repositório privado |
| Relatório | [docs/technical-report.md](technical-report.md) |
| Evidências | [Matriz e índice](evidence-index.md) |
| Execução | [README](../README.md) |
| Vídeo | Pendente de publicação e inserção do link final |

## Acesso da banca

1. Confirme o usuário GitHub de cada avaliador pelo canal oficial da disciplina.
2. Na conta proprietária, abra o repositório e entre em **Settings → Collaborators → Add people**. Selecione a conta confirmada e envie o convite quando autorizado. [GitHub Docs](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/repository-access-and-collaboration/inviting-collaborators-to-a-personal-repository)
3. Aguarde o aceite e confirme que a conta convidada consegue abrir a `main`, o relatório e o índice. Mantenha o repositório privado.
4. Confira o link do vídeo em uma sessão sem acesso da conta proprietária. Verifique duração, reprodução do início ao fim e permissões da banca.
5. Insira os dois links na plataforma da FIAP e confira a confirmação de entrega.

## Execução para avaliação

Com acesso ao repositório, clone a `main`, siga o README para configurar um `.env` local, baixe o modelo público Pose Landmarker Lite e execute `docker compose up --build -d --wait`. Abra o dashboard em `http://127.0.0.1:3000`. Configure uma chave local de demonstração. Para novo processamento de áudio são necessários recursos Azure próprios e autorizados. O ambiente local do autor já contém o resultado persistido da consulta fictícia. [Execução e cenários reproduzíveis](demonstration.md)

## Uso do REHAB24-6 no vídeo

A licença do registro permite pesquisa acadêmica ou não comercial por organizações sem fins lucrativos e exige citar o artigo indicado. O registro não explicita as condições de redistribuição de capturas ou recortes em plataformas de vídeo. Para publicar, mostre o gráfico, as amplitudes e a tabela de resultados com o player fora da captura. Use mídia demonstrativa autorizada para mostrar a sobreposição. Antes de divulgar imagens do REHAB24-6 em vídeo público ou não listado, confirme a autorização aplicável com os titulares. [Licença do dataset](https://zenodo.org/records/13305826) · [Artigo SISAP](https://doi.org/10.1007/978-3-031-75823-2_2)
