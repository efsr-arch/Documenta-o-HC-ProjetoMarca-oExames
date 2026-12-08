# SIGEx-HC · F04.2 · Solicitação de acesso

Base: F04.1 homologada em `3ac34a7`. Fontes: seção 5 do roadmap e [SDD geral](SDD-F04.md).

- A rota pública de solicitação abre pelo login e oferece retorno. No institucional, ela comunica a indisponibilidade da integração. Na demonstração, exibe formulário com nome, e-mail, identificação funcional e setor do catálogo existente. O domínio reservado para exemplos é `hc.example`, sem representar domínio oficial.
- O contrato aceita exclusivamente os quatro campos. Limites do SDD: 120, 254 e 64 caracteres para os três textos. Remover espaços externos, preservar Unicode e zeros à esquerda, canonizar e-mail e identificação para deduplicação e validar setor pelo catálogo. Nome e identificação devem conter caracteres de identificação e rejeitar controles.
- Pedidos nascem pendentes, com ID local, revisão inicial 1 e data. Em conflito por e-mail ou identificação, preservar o pedido inicial e retornar a mesma confirmação de recebimento para análise. Identidades com vínculo conhecido usam a mesma confirmação. O diretório demonstrativo usa o ID sintético como identificação e como parte local do e-mail.
- Pinia em memória na mesma SPA, sem token, armazenamento persistente ou chamada institucional. A futura listagem usa a capacidade `acesso.decidir` e o escopo de setor existente. A F04.3 definirá a decisão. A F07 integrará verificação de identidade institucional, autorização do servidor, proteção contra abuso e persistência.
- Testes de domínio: campos, e-mail, setor, papel extra, deduplicação e escopo. Chromium: formulário e teclado em desktop/celular, erro e confirmação, modo institucional indisponível, retorno e bloqueio de rota privada. Preservar todos os gates da F04.1.

## Registro da execução

| Etapa | Resultado |
| --- | --- |
| SDD | Fixado antes dos testes, seguindo o roadmap e o SDD geral. Domínio sintético reservado somente para a demonstração. |
| RED | Os 4 testes de domínio falharam pela ausência do registro de pedidos. Os 3 testes Chromium iniciais falharam pela ausência do link no login da F04.1. |
| GREEN | Rota pública, formulário, esquema Zod existente, feedback, confirmação neutra, store em memória e leitura setorial tipada implementados. O envio não modifica vínculos nem a sessão. |
| REFACTOR | A validação ficou no comando do domínio. A view reutiliza os erros do esquema, foca o primeiro campo inválido e anuncia o resultado. A store consulta os vínculos sintéticos existentes. |
| Revisão independente | Approve para homologação após incluir e testar revisão inicial 1. Teste Chromium reforçado para verificar que a mesma identidade solicitante segue sem vínculo e que a coordenadora consulta uma única pendência do setor na mesma SPA. |

Arquivos criados: `frontend/src/domain/solicitacaoAcesso.ts`, `frontend/src/stores/solicitacoesAcesso.ts`, `frontend/src/views/SolicitarAcesso.vue`, `frontend/tests/solicitacaoAcesso.test.mjs`, `frontend/tests/browser/f04-2-solicitacao.test.mjs` e este SDD. Modificados: `frontend/src/router/index.ts`, `frontend/src/stores/acessoSigexDemo.ts` e `frontend/src/views/Login.vue`.

### Gates

- Frontend 64/64, incluindo os 60 anteriores. Chromium 28/28, incluindo os 24 anteriores. Os quatro novos cenários Chromium foram repetidos após reforçar a cobertura. Backend 9/9 com seis avisos preexistentes.
- Typecheck, dois builds Docker, Compose, `git diff --check` e auditor SETISD 11/11 passaram. Saúde confirmada nas duas variantes e na F03. Capturas revisadas a 1280 e 390 px.
- O roadmap externo registra a F04.1 homologada em `3ac34a7`. O worktree da aplicação estava limpo logo após o commit. O Git na raiz também lista o worktree irmão preexistente. A F04.2 está local e aguarda homologação para commit isolado.
- Manifests e lockfile permanecem iguais ao checkpoint. Os 15 alertas preexistentes estão no [relatório de dependências](AUDITORIA-DEPENDENCIAS-F04.1.md). Os novos hosts preservam a mitigação operacional de R3.

### Homologação

1. Na [demonstração](http://127.0.0.3:18063/login), abra **Solicitar acesso** usando teclado. Envie vazio, confira os quatro erros e o foco no primeiro campo.
2. Use o nome **Pessoa Sintética**, o e-mail `demo-sem-vinculo@hc.example`, a identificação `demo-sem-vinculo` e o setor sintético A. Envie e confira a indicação de aprovação pendente. Retorne ao login e repita a solicitação. A confirmação deve ser igual.
3. Na mesma aba, use `sem-vinculo` / `senha-demo` no login demonstrativo. O acesso deve continuar bloqueado por ausência de vínculo, mesmo após a solicitação. A consulta setorial do registro já está disponível à futura F04.3. A interface de decisão pertence àquela etapa.
4. No [modo institucional com autenticação mock](http://127.0.0.4:18064/login), abra **Solicitar acesso** e confira a mensagem de indisponibilidade, com retorno ao login. A [F03](http://127.0.0.1:18062/login) está disponível para comparação.

A demonstração aceita apenas o domínio reservado de teste. Pedidos permanecem em memória enquanto a SPA estiver aberta. Identidade institucional, domínio e setores oficiais, persistência, privacidade e proteção contra abuso dependem da integração e validação da F07. A tela de login usa os campos institucionais originais para ambos os modos; no modo demo aceita somente as credenciais sintéticas listadas no SDD complementar `SDD-login-demonstrativo.md`.
