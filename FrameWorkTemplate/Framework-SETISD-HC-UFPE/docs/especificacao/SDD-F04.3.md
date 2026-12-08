# SIGEx-HC · F04.3 · Aprovação e recusa de acesso

Base homologada: F04.1 `3ac34a7`, F04.2 `287ca5d` e login individual `4c45fe3`. Fontes: seção 5 do roadmap e [SDD geral](SDD-F04.md).

## Contratos

- A subseção **Solicitações de acesso**, em `/coordenacao/solicitacoes-de-acesso`, exige `acesso.decidir`. A mesma política da F04.1 governa rota, consulta e decisão. A variante institucional não tem implementação de aprovação.
- `listarPedidos(filtros, pagina)` retorna pedidos do setor, contagem de pendentes antes dos filtros e paginação. Busca parcial sem distinção de maiúsculas ou acentos por nome, identificação ou e-mail. A lista preserva pedidos pendentes, aprovados e recusados.
- `decidirPedido({ pedidoId, revisao, decisao, motivo? })` usa a identidade e o setor da sessão vigente. Rejeita campos extras, revisões divergentes e pedidos fora do setor ou já decididos. A recusa exige motivo. Uma decisão bem-sucedida guarda a identidade responsável, a data UTC, o motivo quando informado e incrementa a revisão.
- Para aprovar, o ID funcional deve corresponder à identidade no diretório sintético, o e-mail deve ser o desse ID em `hc.example` e a lotação sintética deve coincidir com o setor do pedido. A aprovação adiciona somente um vínculo ativo de marcadora, sem reativar ou substituir vínculos existentes. Recusar mantém o pedido e não mexe no diretório. A resposta pública para duplicatas e identidades vinculadas permanece igual.
- A confirmação mostra os dados do pedido e submete a revisão visualizada. A profissional aprovada entra com sua própria senha em um novo login. A solicitante sem vínculo já existente e uma segunda identidade sintética do setor A servem aos cenários de aprovação e recusa.
- A trilha local registra origem pública na abertura e identidade da responsável na decisão. Cada evento tem ID próprio, entidade, setor, horário UTC, motivo quando informado, cópias dos estados anterior e posterior e o vínculo criado na aprovação. A consulta da trilha é setorial. A interface mostra os horários em `America/Recife`.

## Limites e aceite

O registro e os vínculos sobrevivem a logout/login e navegação na mesma SPA. Recarregar, fechar a aba ou abrir outra aba inicia um estado independente. A revisão evita sobrescrever decisões obsoletas nesse registro em memória. A F07 cobre identidade institucional, persistência, autorização no servidor, auditoria durável e concorrência transacional.

Os testes devem verificar escopo, pesquisa e filtros, decisão e autoria, rejeição de vínculos duplicados e identidades não verificadas, revisão obsoleta, recusa sem acesso, login da marcadora aprovada e bloqueio de rota e comandos para os demais perfis. Preservar as regressões anteriores e conferir a interface em 1280 e 390 px.

## Registro da execução

| Etapa | Resultado |
| --- | --- |
| SDD | Contratos da F04.3 registrados após o fechamento dos dois commits homologados e a atualização do roadmap de referência. |
| RED | Seis cenários de domínio falharam pela ausência dos comandos. O cenário Chromium falhou pela ausência do link de Coordenação no checkpoint anterior. |
| GREEN | Consulta setorial, filtros, paginação, decisão validada, vínculo ativo de marcadora e histórico de pedidos implementados. A candidata aprovada entra com a credencial existente. |
| REFACTOR | O registro de pedidos e a atualização de vínculos compartilham o estado privado da store demo. Os comandos derivam o ator da sessão e as consultas devolvem cópias dos dados. A interface reutiliza Card, Button e PaginacaoTabela. |
| Revisão independente | Request Changes para alinhar a rota, o fuso e a trilha ao SDD geral. Dois testes de auditoria reproduziram ausência de evento e concessão sem preparo do evento. A formatação sob UTC reproduziu a diferença de horário. Corrigidos os três itens e adicionado teste Chromium com fuso do navegador em UTC. Nova revisão Approve. |
| Validação automatizada | Frontend 77/77, Chromium 35/35 com R1, R2 e R3, backend 9/9 com seis avisos de depreciação, typecheck, builds Docker das duas variantes, Compose, `git diff --check` e auditor SETISD 11/11. Os três health checks retornaram saudável com SQLite conectado e AGHU desativado. A varredura dos ativos institucionais não encontrou as senhas demonstrativas verificadas. Quatro testes Chromium também passaram no build isolado de `287ca5d`. |
| Validação visual | Lista, conferência de aprovação e estado após recusa capturados a 1280 e 390 px. O Chromium confirmou ausência de overflow horizontal na lista. |
| Homologação | A aprovação manual da F04.3 está pendente. A implementação permanece sem commit. |

## Roteiro de homologação

1. Abra a [demonstração](http://127.0.0.3:18073/login). Tente entrar com `sem-vinculo` / `senha-demo` e com `recusa-demo` / `recusa123`. Ambos começam sem vínculo.
2. Use **Solicitar acesso** e receba a confirmação de análise. Volte pelo link **Voltar ao login** entre os envios. Use os dados sintéticos abaixo.

   | Nome | Identificação funcional | E-mail | Setor |
   | --- | --- | --- | --- |
   | Profissional Sintética A | `demo-sem-vinculo` | `demo-sem-vinculo@hc.example` | A |
   | Profissional Sintética Recusa | `demo-acesso-recusado` | `demo-acesso-recusado@hc.example` | A |
   | Solicitante de outro setor | `outra-sintetica` | `outra-sintetica@hc.example` | B |

3. Entre como `coordenadora` / `coord123`. Abra **Coordenação → Solicitações de acesso**. Confira duas pendências e a ausência do pedido B. Busque pelo e-mail da primeira profissional, abra **Revisar solicitação** e selecione **Confirmar aprovação**.
4. Limpe a busca, revise o segundo pedido e tente recusá-lo sem motivo. Informe um motivo sintético e confirme a recusa. Consulte os filtros **Aprovada** e **Recusada** para conferir a autoria, o horário e o motivo. O total pendente deve chegar a zero.
5. Use **Sair** na interface e tente `recusa-demo` / `recusa123`, que continua sem acesso. Entre com `sem-vinculo` / `senha-demo`. Essa identidade passa a operar como Marcadora do setor A. Preserve a mesma aba e use a navegação da aplicação durante todo o roteiro.
6. A [variante institucional com autenticação mock](http://127.0.0.4:18074/login) preserva o login do framework. O usuário técnico `admin` / `admin` recebe acesso negado para a rota de decisão. A [referência F03](http://127.0.0.1:18062/login) usa outro host loopback.
