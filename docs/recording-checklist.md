# Checklist de preparação da gravação

## Tela e janelas

- [ ] Configure captura em 1920 × 1080 e navegador em 100%. Faça uma captura curta e confira se textos, gráficos e controles continuam legíveis.
- [ ] Organize abas na ordem do roteiro. Deixe dashboard, vídeo, áudio, anomalias, prontuário de fusão e relatório técnico abertos.
- [ ] Oculte notificações, favoritos pessoais, contas conectadas e terminais de configuração. Entre na aplicação antes de compartilhar a tela.
- [ ] Confira esqueleto, player, gráfico angular, alertas e linha do tempo com o tamanho de janela que será gravado.

## Ambiente e dados

- [ ] Use um ambiente de demonstração isolado. Inicie PostgreSQL, API e frontend. Aguarde o health check e a conclusão das migrations.
- [ ] Inicie os workers de vídeo, anomalias e fusão. Se Azure estiver configurado, inicie o worker de áudio e confirme um relatório realmente concluído antes da gravação.
- [ ] Prepare ANOM-normal, ANOM-anomaly e FUS-coincident conforme o roteiro. Deixe um alerta aberto para a revisão ao vivo.
- [ ] Processe antecipadamente o vídeo e confirme o desvio que será exibido. Tenha um arquivo de envio e um relatório já concluído disponíveis.
- [ ] Verifique a gravação fictícia em português no player. Sem Azure, ensaie a explicação do estado pendente e use o seed para a demonstração de fusão.
- [ ] Mantenha chaves apenas na configuração local. Confira que a área de captura contém somente prontuários e mídia de demonstração. [Roteiro técnico](demonstration.md)

## Ensaio e conferência final

- [ ] Faça um teste de microfone e som da aplicação. Use fones para evitar retorno e reduza o volume do clipe em relação à narração.
- [ ] Cronometre um ensaio completo. Mire 14:00, incluindo abertura, carregamentos, transições e encerramento. Preserve 1:00 de margem até o limite de 15:00.
- [ ] Se houver espera de processamento, abra o relatório já pronto no histórico e indique quando ele foi preparado.
- [ ] Antes da publicação, reproduza o arquivo do início ao fim. Confira legibilidade, volume, privacidade, duração e reprodução dos dois clipes.
- [ ] Após publicar o vídeo, valide o link em uma sessão com as permissões previstas para a banca e atualize o checklist da entrega. [Roteiro final](final-presentation-script.md)

- [ ] Prepare localmente o recorte PM_012, câmera 17, repetição 1. Verifique o relatório em modo Unilateral / Direito, a reprodução, a sobreposição e o botão **Ver repetição**. Cite o artigo de Černek, Sedmidubský e Budíková. Mantenha o player fora da captura pública ou confirme autorização para divulgar imagens. [Condições para publicação](submission-instructions.md#uso-do-rehab24-6-no-vídeo) Atribuição e condições estão no [relatório de validação](validation-report.md#validação-com-vídeos-reais-de-fisioterapia--rehab24-6).
