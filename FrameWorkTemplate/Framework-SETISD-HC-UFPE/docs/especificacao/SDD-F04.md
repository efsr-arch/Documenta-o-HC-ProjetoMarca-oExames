# SIGEx-HC — SDD da F04: Gestão da coordenação e controle de acesso

**Estado:** planejamento aprovado. **Primeiro incremento:** F04.1, GREEN 2 e REFACTOR 2 validados. F04.1 homologada no escopo demonstrativo e aprovada para commit isolado. **Base:** commit isolado da F03 `d6ee42b7ff882665914356e3462ea289a2d468f8`.

Este SDD detalha a seção 5 do `SIGEx-HC-Roadmap-de-Desenvolvimento(1).md` consultado em `~/Downloads` (SHA-256 `884cea0d30fdf2825e0e45c7d9a45347bced5f95268630286c2a2032d43fda07`). Também se apoia no fluxo institucional em `Documentação/`, no [contrato do framework](SPEC.md), no [modelo de dados](04-modelo-dados.md), na [arquitetura](../ARCHITECTURE.md), na [autenticação](../AUTHENTICATION.md) e no [padrão de auditoria](../AUDITORIA_E_LOGS.md). Os identificadores F04.1–F04.6 ligam os contratos, os testes e os checkpoints ao roadmap.

## 1. Auditoria inicial e checkpoint de entrada

| Evidência | Estado observado |
| --- | --- |
| Raiz do Git | `Documentação HC - Projeto Marcação de Exames - Github`. A pasta da aplicação é `FrameWorkTemplate/Framework-SETISD-HC-UFPE`. |
| Worktree principal | `feat/gestao-coordenacao` em `3b2679d4c41664c7f4df3bfdc83ae63d75b34d98`, ponto compartilhado com o histórico descartado. O reflog registra criação a partir desse HEAD. Na auditoria inicial o Git mostrava o worktree irmão como diretório não rastreado, sem diferenças nos arquivos rastreados do worktree principal. |
| Worktree da base | `FrameWorkTemplate/SIGEx-HC-ajustes`, branch `feat/ajustes-marcacao` em `516cef473cccbfa2cc5da32ac34237724252d90c`, igual à referência local `origin/feat/ajustes-marcacao`. |
| Divergência | Um commit exclusivo da branch dedicada e dois da branch de ajustes. A comparação é local. |
| F01 | Commit `3965c6c`, ancestral de `516cef4`. Filtros de intervalo nas seis telas especificadas e regressões de intervalo, relatórios e exportação. |
| F02 | Commit `516cef4`. Importação CSV AGHU com prévia, confirmação, pendências e agrupamento por protocolo, tipos por item e paginação compacta. Contrato do Forms e chave externa do item seguem pendentes. |
| F03 | Sete arquivos locais no worktree de ajustes, incluindo catálogo, serviço de cópia, componente e testes. A busca nas referências, no reflog e entre objetos Git inalcançáveis não encontrou commit isolado da F03. O roadmap registra o mesmo checkpoint pendente. |

Arquivos locais da F03, relativos à pasta da aplicação:

| Situação | Arquivos |
| --- | --- |
| Modificados | `frontend/src/data/filaMarcacao.ts`, `frontend/src/types/solicitacao.ts`, `frontend/src/views/FilaMarcacao.vue` |
| Não rastreados | `frontend/src/components/PreparoExame.vue`, `frontend/src/data/catalogoPreparos.ts`, `frontend/src/services/preparoExames.ts`, `frontend/tests/preparoExames.test.mjs` |

**Regularização concluída:** após a homologação técnica e visual, os sete arquivos foram registrados em `d6ee42b` em `feat/ajustes-marcacao`. A branch `archive/gestao-coordenacao-pre-realignment` preserva integralmente `3b2679d`, inclusive os contratos, manuais e as implementações de backend, agenda, prioridade, preparos e operação daquele histórico. A adoção desse conjunto anteciparia fases e substituiria partes da base aprovada. O SDD acompanhou o realinhamento no worktree. `feat/gestao-coordenacao` está em `d6ee42b`, sem upstream configurado ou referência remota homônima. A consulta somente leitura por `git ls-remote --exit-code --heads` retornou 2, sem branch correspondente no origin. `git worktree list --porcelain` confirmou um único worktree para essa branch e `git merge-base --is-ancestor` confirmou F01, F02 e F03. O worktree de ajustes ficou limpo e um commit à frente de sua referência remota local.

### Integração efetiva na base de ajustes

| Área | Evidência e implicação |
| --- | --- |
| Login e sessão | `src/auth/auth.py` e `src/routers/auth.py` implementam AD/LDAP ou mock, JWT e refresh com cookie HttpOnly. O cliente usa `stores/auth.ts`, `services/api.ts` e `/api/users/me`. O mock observado autentica o administrador sintético. A consulta AD e o painel administrativo exigem o grupo técnico no servidor. |
| Autorização do SIGEx | O roteador Vue verifica autenticação básica. Na base de ajustes, `src/main.py` inclui health, auth, admin e pacientes. A inspeção do código não encontrou vínculo SIGEx por setor nem autorização operacional persistente nessa base. O auditor institucional analisa a estrutura e não comprova esses controles de negócio. |
| Operação | Importação, filas, transferências, histórico e telas gerenciais usam Pinia, serviços locais ou dados de demonstração. A administração de equipe é visual. Visão Geral e relatórios têm referências próprias e podem divergir das filas. O backend do framework e seu exemplo de pacientes continuam com suas proteções existentes. |
| Preparo | A F03 usa `PreparoExame.vue`, `preparoExames.ts` e `catalogoPreparos.ts`. Identifica preparos por origem e código, mostra ausência e copia texto com aviso demonstrativo. |
| Prioridade | `data/filaEspera.ts` atribui valores demonstrativos na escala 0/20/40/60/80/100; a fila apresenta a barra. A base de ajustes não tem cálculo configurável com evidências normalizadas. Campos exibidos em fixtures e dados do CSV não serão presumidos como evidências. |
| Histórico divergente | O commit arquivado contém APIs SIGEx, persistência e lógica diferente para papéis, preparo e prioridade. A branch da F04 segue a ancestralidade de `feat/ajustes-marcacao` e do checkpoint F03. |

A skill `pages:write-page` orientou a preparação do documento no formato de especificação do repositório. O trabalho futuro acrescenta telas identificadas à aplicação existente, preservando os componentes institucionais e o escopo visual da fase.

### Verificações executadas na auditoria inicial

A base de referência foi copiada para um diretório temporário a partir de `516cef4`, com os sete arquivos locais da F03. Os worktrees originais serviram à leitura. A cópia usou uma configuração derivada de `.env.example`.

| Comando | Resultado |
| --- | --- |
| `node --import <loader-local-tsx> --experimental-test-isolation=none --test tests/*.test.mjs` | 53 testes passaram, incluindo 6 da F03. A chamada inicial ao CLI do `tsx` esbarrou na restrição de socket IPC do sandbox. |
| `timeout 30s env ENV=development POSTGRES_DSN= <venv>/bin/python -m pytest -q` | 9 testes passaram e 6 avisos de depreciação. O primeiro ensaio ficou aguardando a inicialização do TestClient dentro do sandbox. A execução autorizada fora dele usou a cópia temporária e SQLite. |
| `npm run build` | Typecheck do Vue e build do Vite passaram. |
| `python audit_framework.py .` | 11/11 (100%) na cópia da base com F03 e também no worktree principal. |
| `docker compose version` e `docker compose config --quiet` | Compose v5.8.0 e configuração válida. A consulta `docker version --format '{{.Server.Version}}'` recebeu acesso negado ao socket. Build e execução do contêiner pendentes. |
| Docker e saúde na regularização | `docker build -t sigex-f03-homologacao-local .`, `docker run` com loopback, SQLite temporário e AGHU desabilitado, `curl --fail --silent --show-error http://127.0.0.1:18042/api/health` | Build e inicialização passaram. Saúde retornou `healthy` com SQLite conectado. |
| Navegador na regularização | Execução em Chromium e revisão de capturas em desktop e viewport de 390 px, em `http://127.0.0.1:18042` | Login mock, preparo local por código, ausência para exame de mesmo nome, importação de protocolo sintético, cópia individual A/B, aviso e acentuação em texto, alternativa manual da área de transferência e largura móvel conferidos. |

## 2. Arquitetura compartilhada

1. **Sessão e autorização.** Reutilizar a tela e a store de autenticação, o layout e os interceptadores Axios. A demonstração usa uma variante de sessão explicitamente configurada no ambiente de homologação, desligada por padrão, separada do JWT institucional. A identidade sintética é determinada pelo cadastro de demonstração e pelo vínculo concedido, nunca por um papel escolhido no formulário. Uma sessão sintética não gera nem envia JWT e não autoriza APIs do framework. O login normal e seus controles permanecem no fluxo AD/mock atual. Exigir habilitação explícita para empacotar/servir os fluxos de demonstração e testar sua indisponibilidade em configuração institucional.
2. **Política de acesso.** Uma matriz central de capacidades e um avaliador que combina sessão, vínculo ativo, setor do recurso e capacidade. Vue Router, navegação, botões e comandos das stores consultam a mesma política. O guard aguarda a sessão; encaminha visitantes ao login, apresenta acesso negado para sessão sem capacidade e evita redirecionamento circular. A validação também ocorre ao executar a ação. Mudanças de sessão limpam seleção, visualização e dados de tela do usuário anterior. Capacidades de demonstração jamais mapeiam automaticamente grupos do AD ou um administrador técnico a acesso a pacientes.
3. **Dados e comandos de demonstração.** Serviços TypeScript com contratos tipados e Pinia como estado compartilhado na mesma SPA. Pedidos, equipe, versões e atribuições sintéticas sobrevivem à troca de identidade na mesma aba; recarregar ou fechar a aba reinicia a demonstração e requer nova sessão sintética. Sem senhas ou informações reais nesse estado. Reutilizar `stores/filas.ts`, o componente da F03 e as estruturas existentes de filtros e paginação. Usar IDs opacos e estáveis de identidade, setor, solicitação e item. Identificação da equipe difere de solicitante, prontuário e código do paciente.
4. **Integridade e trilha.** Cada comando valida a sessão atual, os recursos afetados e a revisão esperada antes de alterar dados. Em uma operação local, aplicar a mudança completa e registrar evento no mesmo fluxo síncrono. Evento com ID, horário UTC, ator da sessão quando autenticado, entidade, setor, ação, motivo e estados anterior/novo necessários. Pedidos públicos registram origem pública e horário sem atribuir um ator autenticado. Exibir horários em `America/Recife`. Históricos e versões anteriores ficam consultáveis dentro das permissões aplicáveis. Eventos locais servem à homologação funcional.
5. **Integração futura.** Os contratos abaixo são comandos da aplicação, não URLs HTTP da F04. Na F07, os contratos passam a routers FastAPI protegidos por padrão, schemas Pydantic, controllers, providers e banco local via SQLAlchemy/Alembic. Sessão, capacidade e setor são derivados e revalidados no servidor. O envio público exige controles de abuso e resposta anti-enumeração. Transações e restrições de unicidade cobrem revisão, idempotência, auditoria e estado. Usar `registrar_auditoria()` com IP, estados anterior/novo e categorias `SEGURANCA` (identidade), `CONFIGURACAO` (preparos, prioridade) e `NEGOCIO_CLINICO` (redistribuição operacional). F07 também abrange revogação de sessões, redistribuição persistente, retenção e controles institucionais de segurança. Esta fase usa somente dados sintéticos e mantém as proteções efetivas dos endpoints existentes.

### Matriz de capacidades para aprovação

| Capacidade | Marcadora | Coordenadora | Administrador SETISD |
| --- | --- | --- | --- |
| Visão Geral | Operacional no escopo | Operacional no setor | Indicadores agregados autorizados |
| Filas, importação, detalhe e ações já existentes | Dentro do escopo | Dentro do setor | — |
| Histórico | Operações permitidas no escopo | Operações no setor | Trilha técnica autorizada, separada do histórico de pacientes |
| Preparo vigente para consulta/cópia | Dentro do escopo operacional | Dentro do escopo operacional | — |
| Relatórios gerenciais | — | Dentro do setor | Agregados mediante capacidade explícita, sem detalhes individuais ou exportação individual |
| Solicitações de acesso e equipe | — | Decide e administra marcadoras do próprio setor | Provisionamento técnico separado |
| Preparos e prioridade | — | Configura no escopo autorizado | — |
| Identidades, provisionamento de coordenadoras e permissões técnicas | — | — | Sim |
| Agenda e incompatibilidades do roadmap | Fora do escopo funcional da F04 | Fora do escopo funcional da F04 | Fora do escopo funcional da F04 |

Para a homologação, usar no mínimo dois setores sintéticos, perfis ativos, identidade sem vínculo e marcadora inativa. Dados sem setor verificável só podem aparecer nas operações demonstrativas se um conjunto sintético receber recorte explícito. Unidade solicitante do CSV não significa setor responsável pelo tratamento. Indicadores agregados devem usar uma visualização com contrato agregado próprio, sem carregar detalhes individuais; onde faltar um recorte aplicável, usar estado vazio. O alcance definitivo das permissões, incluindo exportação agregada SETISD e cobertura entre setores, depende de homologação.

## 3. Contratos e critérios de aceite

Erros de domínio propostos: `invalido`, `sessao_ausente`, `sem_permissao`, `indisponivel`, `conflito`. Mensagem clara no formulário. Para um recurso de setor alheio, usar a mesma resposta de recurso indisponível; o comando público tem resposta específica, detalhada abaixo. Paginações e contadores seguem o recorte autorizado.

### F04.1 — Perfis, permissões e navegação

- **Contratos:** `SessaoSigex` com `identidadeId`, `perfil`, `setorId` quando aplicável, `modo` e vínculo ativo; `pode(capacidade, recurso?)`; comando técnico `provisionarCoordenadora(identidadeId, setorId)`, que usa identidade sintética verificada e vínculo único. Permissões técnicas seguem a matriz, inclusive ausência de herança operacional.
- **Interface:** layout institucional, menu e página inicial adequados à sessão. Criar `/coordenacao`, com rotas filhas `solicitacoes-de-acesso`, `equipe`, `preparos` e `prioridade` disponibilizadas incremento a incremento. Guard único para acesso direto, inclusive detalhes, aliases e rotas antigas equivalentes. Manter a área técnica separada. Reutilizar o padrão de feedback e acessibilidade, com estados de sessão em carregamento, expirada, sem vínculo e acesso negado.
- **Aceite e RED:** testar matriz completa, ausência de sessão, vínculo inativo, setor alheio, tentativa de provisionar como coordenadora, acesso direto por URL e troca de perfil. Confrontar menu, navegação e comando. Exercitar três perfis, além de sessão institucional com demo desligada. Verificar que o administrador acessa agregados autorizados e o navegador não carrega dados individuais nessa visão. Repetir login/refresh e casos negativos existentes das APIs do framework.

### F04.2 — Solicitação pública de acesso pelo login

- **Contrato:** `solicitarAcesso({nome, emailInstitucional, identificacaoFuncional, setorId})`. Pedido com ID, identidade associada quando verificada, campos declarados, setor, `pendente`, horário e revisão inicial. Campos extras, incluindo papel e senha, são inválidos. Após validação, a mensagem é neutra também em reenvio: “Solicitação recebida para análise. O acesso depende da aprovação da coordenação.”
- **Regras:** validar texto Unicode, espaços externos, limites propostos de 120 caracteres para nome, 254 para e-mail e 64 para identificação funcional, catálogo fechado de setores e domínio permitido configurado para a demonstração. Preservar zeros à esquerda na identificação funcional. Canonizar e-mail para busca e conferir identidade pela combinação com a identificação funcional no diretório sintético na decisão. Evitar duplicatas por identidade canônica quando conhecida e por par normalizado ou conflito de e-mail/identificação já em análise. Contas vinculadas e pedidos já encerrados preservam seus registros e recebem a mesma resposta pública. Reabertura de recusas depende de política institucional.
- **Aceite e RED:** dados inválidos por campo; envio válido; duplo clique e reenvio; confirmação pública indistinguível para duplicidade; pedido permanece pendente no mesmo estado compartilhado e login sintético segue sem acesso. Neste checkpoint, verificar visibilidade pelo serviço de consulta autorizado da coordenação; a lista com ações chega na F04.3.

### F04.3 — Aprovação e recusa

- **Contratos:** `listarPedidos(filtros, pagina)`, com total de pendentes do setor além dos resultados paginados; `decidirPedido({pedidoId, revisao, decisao, motivo?})`. Pedido retém autor da decisão, horário, situação e motivo. A identidade da coordenadora e seu setor vêm da sessão.
- **Regras:** única transição de `pendente` para `aprovado` ou `recusado`. Na aprovação, confirmar par e-mail/identificação e lotação no diretório sintético e conferir conflito de identidade, vínculo ou papel. Aprovação cria exclusivamente vínculo ativo de marcadora no setor do pedido. Pedido recusado não cria ou altera vínculo. Motivo obrigatório na recusa, opcional na aprovação. Uma conta inativa existente usa a reativação autorizada da F04.4.
- **Aceite e RED:** contagem, listagem e detalhes mínimos do setor; aprovadora registrada; aprovadas entram como marcadoras; recusadas seguem sem acesso. Exercitar revisão desatualizada, decisão repetida, pedido alheio, identidade ou lotação não conferida e tentativa de elevar papel. Verificar que falhas preservam pedido, equipe e histórico.

### F04.4 — Equipe e redistribuição

- **Contratos:** `listarEquipe({busca, situacao, pagina})`; `alterarVinculo({vinculoId, revisao, acao, motivo})`; `listarAtribuicoesPendentes(vinculoId)`; `redistribuir({solicitacaoId, revisao, destinoVinculoId, motivo})`. Atribuição operacional usa ID próprio de vínculo e preserva rótulos legados e autores de operações.
- **Regras:** listar marcadoras do setor, buscar por nome ou identificação e filtrar ativas/inativas. Exigir confirmação e motivo para desativar, reativar ou redistribuir. Inativação bloqueia próximos comandos e guard, encerra a sessão sintética visível quando aplicável e preserva vínculos e operações históricas. Reativação exige ação explícita e novo login. Redistribuição individual de pendência ainda aberta para marcadora ativa do mesmo setor, dentro da store de filas. Mostrar pendências atribuídas à inativa; registro legado sem vínculo inequívoco permanece para conferência. Registrar atribuição anterior e nova.
- **Aceite e RED:** desativar uma conta aprovada, confirmar bloqueio de nova operação e acesso, reencontrar a atribuição pendente, redistribuir e reativar com novo login. Validar busca, filtros e ausência de resultados. Rejeitar alvo inativo, alheio, vínculo técnico, revisão vencida e solicitação encerrada. Comparar histórico antes e depois. Revogação real de sessões e redistribuição persistente são itens da F07.

### F04.5 — Preparos dos exames

- **Contratos:** `buscarExames(termo)`, `lerPreparoVigente(chave)`, `listarVersoes(chave)`, `salvarVersao({chave, revisao, tipo, texto, recomendacoes?, fonte, validacao})` e `desativarPreparo({chave, revisao, motivo})`. Chave = origem do catálogo e código estável; versão retém tipo `instrucoes` ou `sem_preparo_explicito`, fonte, autoria, data UTC, número de versão, validação e vigência.
- **Regras:** usar o catálogo F03 como semente única. Consultar código ou nome para encontrar o exame, e usar exclusivamente a chave para vincular e copiar. Ativar no máximo uma versão autorizada por chave; versão nova substitui a anterior e desativação deixa o exame sem preparo vigente até publicação explícita. Rascunhos e versões inativas não estão disponíveis à marcadora. Usar o mesmo formatador para prévia, cópia de teste e cópia F03. Preservar acentuação, quebras de linha e texto como conteúdo literal. Aceitar publicação no modo demo somente para texto sintético com aviso explícito, inclusive na área de transferência. Dados de exemplo sem orientação assistencial gerada. Validação clínica oficial depende da instância hospitalar. Tratar separadamente ausência de versão vigente e declaração oficial explícita de que o exame dispensa preparo; sua representação na demonstração leva o aviso sintético.
- **Aceite e RED:** editar um exame e copiar versão vigente como marcadora no fluxo F03; comparar texto integral e outro código homônimo; consultar versões e desativar; impedir edição e leitura do histórico pela marcadora. Testar falha de clipboard, ausência de cadastro, ausência explícita e múltiplos exames com preparos independentes. A cópia não altera o estado da solicitação.

### F04.6 — Configuração de prioridade

- **Contratos:** `Pesos = {sid, localizacao, especialidade}`; `Criterio = {valor: numero | null, origem, regraDeNormalizacao?}`; `simularPrioridade({pesos, versaoBase})`; `publicarPrioridade({pesos, versaoBase, motivo})`; `listarVersoesPrioridade()`. Resultado por item com `pontuacao` (nula se incompleta), contribuições e critérios faltantes, indicação de conferência e versão aplicada. Simulação retorna atual/proposta, pontuações, contribuições, posição e variação no mesmo recorte elegível. Versão retém pesos, autor, data e motivo.
- **Regras de cálculo:** `P = (S × wS + L × wL + E × wE) / 100`. Proposta de pesos inteiros percentuais, finitos, entre 0 e 100, somando exatamente 100; zero é permitido na demonstração. Critérios normalizados finitos em [0,100], provenientes de regras autorizadas ou fixtures explicitamente sintéticas. Critério de peso zero está desconsiderado e contribuição é zero mesmo sem valor; ausência em critério com peso positivo deixa a soma incompleta e conserva as demais contribuições conhecidas. Não extrair SID, proximidade ou especialidade do CSV sem evidência autorizada. Dias corridos continuam informativos. Exibir pontuação com até duas casas, sem arredondar para os marcos visuais 0/20/40/60/80/100. O cálculo de ordenação usa a pontuação anterior ao arredondamento de exibição.
- **Ordenação proposta para demonstração:** por item, com resultados completos em ordem decrescente, incompletos em grupo sinalizado e empates por ordem de entrada estável, seguidos de ID. Para protocolo agrupado, mostrar as pontuações independentes e usar a maior pontuação completa para sua posição, sinalizando itens incompletos; protocolo sem resultado completo entra no grupo de conferência. Data/dias corridos não contribuem para a pontuação. Ordem, desempate, elegibilidade e agregação são propostas pendentes de homologação. A versão inicial de demonstração usa pesos sintéticos explícitos de 34/33/33 para viabilizar comparação; nenhum peso inicial institucional é presumido.
- **Publicação:** simulação é somente leitura. Confirmar explicitamente, com justificativa, e rejeitar versão base desatualizada. Publicação cria versão e recalcula no mesmo comando somente itens operacionais abertos da fila de marcação ou espera no setor autorizado, aptos ao recálculo e sem resultado congelado. Pendências ainda em conferência, itens concluídos ou históricos e estados congelados ficam fora da mutação. Preservar o estado dos itens recalculados e a referência aos resultados anteriores. Aceitar somente campos numéricos de pesos, sem expressões fornecidas pela interface.
- **Aceite e RED:** testar limites, negativos, valor não finito, total incorreto, peso zero, ausência versus zero conhecido, contribuições, desigualdade de ordenação, empate, protocolo com múltiplos itens, recorte, elegibilidade e preservação do histórico. Verificar efeito nulo da simulação no store, bloqueio de publicação por marcadora, confirmação, versão desatualizada e recálculo limitado. Comparar uma proposta que inverte dois itens sintéticos e um item incompleto que exige conferência.

## 4. Validação e homologação

### Gate por incremento

Após o aceite deste SDD e o checkpoint F03, executar F04.1 → F04.2 → F04.3 → F04.4 → F04.5 → F04.6. Para cada etapa: revisar contrato e casos, registrar RED esperado, implementar GREEN, refatorar, revisar autorização e integridade, executar regressões e validação visual, apresentar roteiro/resultados à equipe e aguardar homologação. Criar commit isolado após autorização expressa. Só iniciar a etapa seguinte com a aprovação da anterior.

### Comandos e evidência previstos

| Verificação | Execução planejada |
| --- | --- |
| Domínio e regressões F01–F03 | `cd frontend && npm test`. Exercitar filtros, paginação, prévia/descartar/confirmar CSV sintético, ocorrência ambígua e cópia por item. |
| Integração frontend | Casos de store, sessão e router por capacidade, revisão, setor e acesso direto; roteiro visual no navegador. |
| Integração backend existente | `python -m pytest -q`. Verificar rotas, login, refresh, consulta AD mock, saúde e proteção de APIs conforme a base. Os comandos de demonstração não são endpoints. |
| Tipos e bundle | `cd frontend && npm run build` executa `vue-tsc` e Vite. Executar `npm exec -- vue-tsc --noEmit` quando for útil isolar o diagnóstico. |
| Lint e formato | A base não declara scripts globais de lint e formatação. Verificar os scripts disponíveis em cada checkpoint e executar `git diff --check`. |
| Auditor SETISD | `python audit_framework.py .`, meta de 11/11. |
| Docker | `docker compose config --quiet`; com daemon disponível e configuração sintética isolada, `docker compose up --build -d`, `docker compose ps`, consulta a `/api/health`, login e verificação após reinício conforme o modo. Evitar reutilizar volumes institucionais. |
| Navegador | Executar o roteiro abaixo com teclado, desktop e viewport móvel de 390 px. Registrar carregamento, vazio, sucesso, falha, foco de modais, rótulos, feedback acessível, visibilidade do SemVer e ausência de rolagem horizontal indevida. |

### Roteiro por checkpoint em ambiente sintético

| Etapa | Passos manuais |
| --- | --- |
| F04.1 | Abrir URL direta da coordenação deslogado; entrar como marcadora e tentar o mesmo endereço; entrar como coordenadora e abrir a área; trocar para SETISD e verificar provisionamento e agregados sem acesso às filas. Conferir menu, voltar/avançar, redirecionamentos, versão e desktop/móvel. |
| F04.2 | No login, abrir Solicitar acesso, provocar erro em cada campo, corrigir e enviar. Repetir o envio e comparar a confirmação. Na mesma SPA, tentar acessar com a nova identidade e confirmar que segue sem vínculo. |
| F04.3 | Enviar três pedidos sintéticos, dois do setor da coordenadora e um alheio. Aprovar um, recusar outro com motivo, conferir contagem e autoria e verificar que o terceiro não aparece. Entrar com as duas identidades decididas e conferir o acesso correspondente. |
| F04.4 | Buscar a marcadora aprovada, filtrar por situação, desativar e confirmar. Tentar novo acesso; listar solicitações atribuídas, redistribuir uma para marcadora ativa do setor e conferir histórico. Reativar com motivo e autenticar novamente. |
| F04.5 | Buscar por código e nome, abrir uma versão, editar texto sintético com acentos e linhas em branco, visualizar e testar cópia. Trocar para marcadora na mesma aba, copiar pela F03, comparar o texto e verificar outro exame. Voltar, consultar o histórico, desativar e conferir indisponibilidade no item. |
| F04.6 | Simular pesos inválidos, depois proposta válida com peso zero; ver contribuições, item incompleto e ordenação comparada. Cancelar e conferir a fila. Publicar com motivo, verificar histórico de versões e casos elegíveis. Conferir que resultados históricos e estados foram preservados, e que marcadora não edita. |

URL planejada para homologação local via Compose: `http://localhost:8000`. URL alternativa do Vite em desenvolvimento: `http://localhost:5173`, com proxy de API para a porta 8000. A URL de cada ambiente será confirmada com o serviço em execução no checkpoint correspondente.

## 5. Decisões para homologação e limites da entrega

| Tema | Aprovação ou dependência |
| --- | --- |
| Git e SDD | Planejamento e realinhamento aprovados. Checkpoint da F03 e histórico divergente registrados localmente. F04.1 passou pelo GREEN e pelo REFACTOR estrutural. A revisão independente aguarda decisão sobre os achados. |
| Identidades e setores | Domínio de e-mail e fonte oficial de identificação funcional; lotação, múltiplos setores, primeira coordenadora e alcance dos agregados SETISD. Fluxos de reabertura e reativação exigem decisão institucional. |
| Preparo | Fonte, responsável pela validação, chave estável por exame/variante e regras de vigência. F04 valida o fluxo sintético; versionamento persistente e controles de publicação oficiais seguem para F07. |
| Prioridade | Homologar normalização e origem de SID, proximidade e especialidade, pesos permitidos, desempate, elegibilidade e agrupamento de protocolos. Firmar quais regras operacionais obrigatórias têm precedência. |
| Operação | F04 preserva o CSV conhecido e a semântica de filtros, filas e histórico. F07 cobre autorização por recurso no servidor, identidade e dados persistentes, revogação, concorrência entre sessões e auditoria efetiva. Integrações AGHU e Forms exigem contratos aprovados. |

Por incremento, registrar no relatório de entrega as regras atendidas, arquivos e decisões, comandos com resultados reais, code review, validação manual e visual, URL confirmada, limitações, estado do Git e aprovação. A fase opera apenas com identidades e dados sintéticos, sem alteração no AGHU e sem automação de WhatsApp. A F04 preserva o refinamento visual global, o painel de finalização e as demais entregas nas fases designadas pelo roadmap.

## 6. Registro do RED da F04.1

| Casos | Resultado observado |
| --- | --- |
| Capacidades dos três perfis, escopo por setor, sessão ausente ou inativa e capacidade desconhecida | 5 falhas esperadas. O ponto de entrada único da política ainda está ausente. A primeira asserção de cada caso reporta essa ausência explicitamente. |
| Menu técnico institucional e acesso direto à fila e ao detalhe | 2 falhas esperadas. A base mostrou links operacionais e gerenciais à conta técnica mock, além de permitir abrir a fila e um detalhe sintético por URL. |
| Menu e navegação de marcadora, coordenadora e administrador demonstrativos | 3 falhas esperadas na entrada da sessão sintética. A SPA carregou a tela de login e ainda não apresentou a seleção de identidade demonstrativa. As asserções de menu, acesso e separação de JWT desses três casos serão alcançadas no GREEN. |
| Controles de navegador | 3 passaram. Rota privada redireciona visitante, login institucional mock continua funcional e o acesso sintético está ausente na variante institucional. |
| Regressão da base | 53 testes de frontend passaram no mesmo comando do RED. O Pytest aprovou os 9 casos do backend, com 6 avisos de depreciação já presentes. Build e typecheck do snapshot F03 passaram e o auditor da branch realinhada retornou 11/11. |

Foram criados [os testes da política](../../frontend/tests/acessoSigex.test.mjs) e [os testes de navegador](../../frontend/tests/browser/f04-1-acesso.test.mjs). O contrato de teste usa `src/domain/acessoSigex.ts` como entrada de `pode`. A interface demonstrativa proposta no teste usa seleção rotulada de identidades sintéticas previamente vinculadas, sem escolha de papel. A seleção fica disponível quando a variante Vite é iniciada com `VITE_SIGEX_DEMO=1`.

- Suíte de domínio e regressão, executada em `frontend/` com o loader local do tsx: `node --import ./node_modules/tsx/dist/loader.mjs --experimental-test-isolation=none --test tests/*.test.mjs`. Resultado de 58 casos, 53 aprovados e 5 falhas esperadas.
- Navegador, executado na raiz da aplicação com `node --test frontend/tests/browser/f04-1-acesso.test.mjs`. O ambiente forneceu `SIGEX_BASE_URL=http://127.0.0.1:18042` (contêiner sintético), `SIGEX_DEMO_URL=http://127.0.0.1:15175` (Vite 5 na cópia isolada com proxy de `/api` ao contêiner), `SIGEX_PLAYWRIGHT_MODULE` (módulo instalado em diretório temporário) e `SIGEX_CHROMIUM_PATH` (Chromium local). Resultado de 8 casos, 3 aprovados e 5 falhas esperadas. A execução inicial com as dependências remanescentes do worktree principal foi descartada por erro de importação de `@vee-validate/zod`. A execução final usou as dependências da base aprovada.

O RED da F04.1 termina com os testes e este registro prontos para revisão. O GREEN autorizado foi executado e está registrado abaixo.

## 7. Entrega do GREEN da F04.1

A política tipada usa as capacidades de `src/domain/acessoSigex.ts`. O JWT e a confirmação de identidade por `/api/users/me` continuam no fluxo institucional. O roteador aguarda a inicialização da sessão antes de aplicar os metadados de rota. O layout lê esses mesmos metadados para renderizar o menu. Os comandos de operação e componentes consultam a política com a sessão atual. A sessão sintética é resolvida por identidade e vínculo na store Pinia, em memória. O cliente Axios cancela chamadas institucionais durante a sessão sintética.

O setor A recebe os registros sintéticos das F01–F03 e o B começa sem esse conjunto. Importações confirmadas ficam separadas por setor na mesma SPA. A prévia de importação e os estados de tela são descartados na troca de sessão. Os filtros, a paginação e a cópia por exame continuam operacionais. O painel técnico consome somente os totais demonstrativos e a área administrativa lista identidades sintéticas com seus vínculos, sem carregar registros individuais de pacientes. O provisionamento aceita uma identidade sintética sem vínculo e um setor permitido, concede somente o perfil de coordenadora e registra responsável e data no estado local.

### Matriz efetiva na aplicação

| Permissão | Marcadora demo | Coordenadora demo | SETISD demo | SETISD institucional |
| --- | --- | --- | --- | --- |
| Visão Geral operacional | Setor do vínculo | Setor do vínculo | — | — |
| Consultar filas/detalhes, encaminhar, importar, copiar preparo, histórico operacional | Setor do vínculo | Setor do vínculo | — | — |
| Coordenação e relatórios | — | Setor do vínculo | — | — |
| Administração técnica | — | — | Sim | Sim |
| Totais demonstrativos | — | — | Sim | — |
| Provisionar coordenadora sintética | — | — | Sim | — |
| Configurações institucionais existentes | — | — | — | Grupo SETISD validado pela sessão institucional |

Solicitações de acesso, equipe, preparo editável e prioridade configurável permanecem com suas capacidades definidas e terão interface e comandos nos incrementos do roadmap. A autorização efetiva por recurso no servidor, persistência e revogação seguem para a F07. O painel institucional de indicadores apresenta estado vazio enquanto não houver uma fonte agregada autorizada.

### Arquivos da entrega

| Área | Criados | Modificados |
| --- | --- | --- |
| Política, sessão e filas | `frontend/src/domain/acessoSigex.ts`, `frontend/src/stores/acessoSigexDemo.ts`, `frontend/src/stores/filasAutorizadas.ts` | `frontend/src/stores/auth.ts`, `frontend/src/stores/filas.ts`, `frontend/src/services/api.ts`, `frontend/src/services/visaoGeralService.ts` |
| Rotas, layout e componentes | `frontend/src/views/AcessoNegado.vue`, `frontend/src/views/AdministracaoSetisd.vue`, `frontend/src/views/Coordenacao.vue`, `frontend/src/views/VisaoGeralAcesso.vue` | `frontend/src/App.vue`, `frontend/src/router/index.ts`, `frontend/src/layouts/DefaultLayout.vue`, `frontend/src/components/ProfileDropdown.vue`, `frontend/src/components/PreparoExame.vue` |
| Fluxos existentes | — | `frontend/src/views/Login.vue`, `frontend/src/views/VisaoGeral.vue`, `frontend/src/views/EntradasSolicitacoes.vue`, `frontend/src/views/FilaEspera.vue`, `frontend/src/views/FilaMarcacao.vue`, `frontend/src/views/Historico.vue`, `frontend/src/views/Relatorios.vue` |
| Build e validação | `frontend/src/vite-env.d.ts` | `Dockerfile`, este SDD e os dois arquivos de teste do RED, complementados com novos casos de regressão |

### Resultado do GREEN

Os dez casos originalmente vermelhos passaram com as mesmas expectativas.

| Caso do RED | Resultado |
| --- | --- |
| Capacidades da marcadora | Passou |
| Capacidades da coordenadora | Passou |
| Capacidades técnicas e ausência de herança operacional | Passou |
| Controle por setor do recurso | Passou |
| Sessão ausente, vínculo inativo e capacidade desconhecida | Passou |
| Menu institucional do grupo técnico sem links operacionais ou gerenciais | Passou |
| Acesso direto do grupo técnico à fila e ao detalhe | Passou |
| Marcadora demonstrativa abre a área operacional e é bloqueada na gestão | Passou |
| Coordenadora demonstrativa abre fila, coordenação e relatórios | Passou |
| SETISD demonstrativo acessa agregados e administração sem registro clínico e sem envio de JWT | Passou |

- **Frontend:** 60/60 com `node --import <loader-tsx> --experimental-test-isolation=none --test tests/*.test.mjs`. São 53 regressões e 7 casos de política. Os dois novos casos cobrem perfil desconhecido, setor ausente e capacidades institucionais.
- **Navegador:** 11/11 com `node --test frontend/tests/browser/f04-1-acesso.test.mjs`. A variante institucional usa o contêiner na porta 18044 e a variante de desenvolvimento usa o Vite 5 na porta 15176 com proxy ao contêiner da F04.1. Três novos cenários verificam vínculos inativos ou ausentes, logout, isolamento dos setores e provisionamento técnico.
- **Docker e visual:** os três perfis foram testados por Playwright no contêiner demonstrativo com 1280 e 390 px. A marcadora passou por intervalo de datas, paginação, detalhe, cópia textual, importação de CSV sintético, cópia por item, histórico e bloqueio da coordenação. A coordenadora abriu gestão e relatórios e foi bloqueada na administração. O SETISD abriu agregados e vínculos sintéticos e foi bloqueado em detalhe individual. Os seis fluxos terminaram com logout. O Chromium registrou as seis capturas para revisão visual.
- **Backend:** 9/9 via `python -m pytest -q` com SQLite em cópia temporária e 6 avisos de depreciação. As verificações de saúde da F03 e das duas variantes F04.1 retornaram `healthy`, com SQLite conectado e AGHU desabilitado.
- **Typecheck, build e auditor:** `npm exec -- vue-tsc --noEmit`, `npm run build` nas duas imagens e `python audit_framework.py .` passaram. Auditor SETISD 11/11. O projeto não define tarefas globais de lint e formatação. `git diff --check` passou.
- **Dependências:** a validação usou uma cópia exata dos arquivos da branch atual com `npm ci`, evitando o `node_modules` antigo do worktree principal. As imagens também usam `npm ci`. O lockfile preexistente produziu 15 alertas no `npm ci` da imagem (13 altos e 2 moderados). A atualização das dependências fica para revisão própria.

### Homologação manual

- Abra a demonstração em `http://127.0.0.1:18043/login`. Use o seletor **Identidade demonstrativa** e **Entrar na demonstração**. As identidades principais são **Marcadora A** (`demo-marcadora`), **Coordenadora A** (`demo-coordenadora`) e **Administrador SETISD** (`demo-setisd`). Nenhuma exige senha.
- **Marcadora:** confira filas, entradas e histórico. Na fila, aplique intervalo sem resultados, limpe e avance uma página. Abra `000134` e copie o preparo. Confira o aviso e as quebras de linha. Importe somente CSV sintético. Tente abrir `/coordenacao`, `/relatorios` e `/administracao` mantendo a sessão SPA. A tela deve informar acesso negado. Confira também a seleção **Marcadora B**, que deve ter acesso à própria fila sem carregar o protocolo de A.
- **Coordenadora:** confira o menu operacional e abra **Coordenação**. Verifique setor A e relatórios. Tente abrir a área técnica na mesma SPA e confira o bloqueio.
- **SETISD:** confira a Visão Geral agregada e a Administração. Verifique que filas, histórico operacional e relatórios estão ausentes e que detalhes são bloqueados. Provisione **Coordenadora convidada** no setor B, saia pelo menu do perfil e entre com a nova identidade na mesma SPA. A área de coordenação deve indicar o setor B.
- **Sessão e largura:** repita a entrada com **Marcadora inativa**, confira a mensagem e verifique o retorno ao login ao encerrar uma sessão. Repita o menu em viewport de 390 px. Uma navegação que recarrega a página encerra a sessão sintética. Os testes verificam o guard mantendo a sessão em memória pela navegação Vue.
- **Modo institucional:** abra `http://127.0.0.1:18044/login`, confira a ausência do seletor e autentique com a conta mock `admin` / `admin`. Digite `/fila-marcacao` e `/solicitacoes/000134` nessa variante. Ambas devem apresentar acesso negado. A homologação anterior da F03 permanece na porta 18042.

Para construir novamente, use `docker build --build-arg VITE_SIGEX_DEMO=1 -t sigex-f041-demo:green .` e `docker build -t sigex-f041-institucional:green .`. Os contêineres usam publish em loopback nas portas 18043 e 18044, `ENV=development`, `POSTGRES_DSN=` e volumes temporários separados para SQLite.

### Pontos para avaliação no REFACTOR

Centralizar a associação dos conjuntos iniciais ao setor em um catálogo de demonstração, reduzir a duplicação dos fixtures de homologação e consolidar a apresentação dos estados de sessão e acesso negado. O REFACTOR e o próximo incremento aguardam autorização.

## 8. REFACTOR e revisão independente da F04.1

**Recomendação independente: Request Changes.** Dois achados de sessão requerem correção e nova validação antes do aceite. Um achado operacional foi reproduzido na configuração anterior e mitigado com hosts distintos nos ambientes revisados. A revisão examinou o diff completo contra `d6ee42b`, incluindo os arquivos novos, e usou o roadmap e este SDD. O revisor fez análise somente leitura. Os testes defensivos foram executados separadamente com dados sintéticos.

### Comparação estrutural

| Antes | Depois | Justificativa |
| --- | --- | --- |
| Identidades, setores e vínculo dos dados iniciais definidos dentro da store | Catálogo em `frontend/src/data/acessoSigexDemo.ts`, com um recurso setorial comum às filas, Visão Geral, histórico e relatórios | O cadastro sintético e o estado mutável têm responsabilidades distintas. A política avalia o mesmo recurso em todos os consumidores. |
| O guard repetia a verificação de sessão e resolvia novamente uma rota conhecida | `decidirAcesso` classifica os metadados uma vez para guard e menu | Mantém visitante sem sessão e usuário sem capacidade com destinos distintos, usando a mesma decisão. |
| Coleção setorial de capacidades com tipo genérico e teste institucional em duas expressões | Coleção tipada por `Capacidade` e permissões institucionais explícitas | Mantém o vocabulário fechado e facilita revisar novas capacidades. |
| A troca de sessão percorria todas as filas e podia instanciar stores sem uso | O descarte atua no setor da sessão anterior | A prévia segue o vínculo que a abriu. Lotes confirmados continuam disponíveis só no setor correspondente. |

Foram modificados nesta etapa `frontend/src/domain/acessoSigex.ts`, `frontend/src/router/index.ts`, as stores `acessoSigexDemo.ts` e `filasAutorizadas.ts`, `ProfileDropdown.vue` e as views `AdministracaoSetisd.vue`, `Coordenacao.vue`, `EntradasSolicitacoes.vue`, `Historico.vue`, `Relatorios.vue` e `VisaoGeral.vue`. Foram criados o catálogo `frontend/src/data/acessoSigexDemo.ts`, o teste dos achados e o relatório de dependências. O teste de acesso ganhou duas regressões adicionais. As dez expectativas originais e a matriz da seção 7 foram preservadas.

### Achados da revisão

| ID e severidade | Arquivo e linha | Evidência e impacto | Correção para aprovação |
| --- | --- | --- | --- |
| R1 · Média, bloqueante | `frontend/src/services/api.ts:67–82`; `frontend/src/stores/auth.ts:26–38` | O Chromium simulou a renovação institucional com mudança de identidade. A API de teste negou o acesso, mas a interface conservou a área técnica anterior e a ação foi repetida uma vez com a nova credencial. Há inconsistência entre o principal exibido e a sessão enviada ao servidor. | Revalidar identidade e grupos antes de repetir a requisição. Invalidar a sessão local quando o principal mudar e descartar ações pendentes desse principal. |
| R2 · Média | `frontend/src/router/index.ts:99–102`; `frontend/src/stores/auth.ts:112–125` | Com a restauração de sessão simulada como pendente, a tela pública de login não apresentou o formulário durante a janela de observação. O guard também espera em rotas públicas e o cliente não limita a espera. | Montar uma entrada pública recuperável durante a restauração. Impor limite de espera e manter o guard das rotas privadas fechado até identificar a sessão. |
| R3 · Média, mitigado na homologação revisada | `src/routers/auth.py:36–45,94–103` | O controle com duas portas no mesmo host confirmou que o escopo do cookie lembrado alcançava ambas. O teste do endereço institucional revisado, em outro host, passou. O servidor mantém seu cookie HttpOnly e as portas legadas continuam com a mesma regra de escopo. | Usar os hosts distintos publicados abaixo nas validações e seguir esse padrão nas próximas versões do ambiente de homologação. |

Os três cenários originais de revisão estão em [f04-1-achados.test.mjs](../../frontend/tests/browser/f04-1-achados.test.mjs), separados da suíte de aceite. No controle de revisão, os três falharam pelas asserções esperadas. Nos novos endereços, o controle de isolamento institucional passou. R1 e R2 aguardam autorização para correção. O revisor não encontrou achados críticos ou altos no diff de implementação. Os alertas altos do npm pertencem à árvore preexistente e estão no [relatório de dependências](AUDITORIA-DEPENDENCIAS-F04.1.md), com os 15 pacotes, os GHSA associados e um plano separado para as atualizações.

### Gates e ambiente revisado

- Frontend 60/60 com o mesmo loader tsx e suíte de domínio. Chromium 13/13 com Playwright. Os dois testes adicionais confirmaram que parâmetros e armazenamento do navegador não habilitam o modo sintético e que o logout descarta o rascunho de importação.
- Pytest 9/9 em SQLite, com os seis avisos preexistentes. Typecheck, builds Docker demonstrativo e institucional, `docker compose config --quiet`, `git diff --check` e auditor SETISD 11/11 passaram.
- Chromium nos contêineres revisados em 1280 e 390 px aprovou os seis fluxos de perfil. Confirmados menus, coordenação, gestão técnica, filtros, paginação, consulta e cópia de preparo, importação sintética, histórico e logout. As capturas foram inspecionadas.
- A variante demonstrativa revisada está em `http://127.0.0.2:18045/login`; a institucional, em `http://localhost:18046/login`. A F03 segue em `http://127.0.0.1:18042/login`. Os três health checks retornaram `healthy`, SQLite conectado e AGHU desabilitado. Os endereços da seção 7 registram a configuração anterior.
- A branch continua em `d6ee42b`, com o trabalho da F04.1 inteiro local. Os manifests npm estão iguais aos da F03. Não houve alteração do backend nesta etapa.

Para homologar, siga o roteiro da seção 7 usando **os endereços revisados acima**. O seletor demonstrativo oferece Marcadora A, Coordenadora A e Administrador SETISD sem senha. O institucional usa a conta mock `admin` / `admin` para teste do framework. A F04.1 mantém o controle demonstrativo no frontend. A aprovação final e o commit ficam condicionados à decisão sobre R1 e R2, à reexecução da revisão e à homologação.

## 9. RED 2, GREEN 2 e REFACTOR 2

O RED 2 ampliou os testes defensivos de sessão em `frontend/tests/browser/f04-1-achados.test.mjs`. Na variante anterior, 8 de 10 cenários falharam conforme esperado. A identidade e os grupos renovados não eram confirmados antes das operações, o login público aguardava a restauração e as falhas ou respostas demoradas não permitiam recuperação adequada. A restauração rápida sem token salvo e o isolamento operacional por host passaram como controles.

A autenticação e o transporte de operações protegidas agora têm responsabilidades diferentes. A store confirma a identidade com `/api/users/me` usando o candidato a token, valida o principal e os grupos e só então publica a sessão. O interceptor compartilha uma renovação por contexto, limita cada operação a uma repetição e reaplica a capacidade antes de reenviar e antes de entregar a resposta. A consulta institucional de administração e a tela de exemplo informam sua regra de autorização usando a política existente. Mudança inesperada de principal ou uma renovação inválida encerra o contexto institucional e invalida as operações da sessão antiga.

A restauração inicial recebe **cinco segundos no total** para identificar a sessão, incluindo eventual renovação de JWT salvo expirado. O prazo permite as duas chamadas esperadas em condições normais e limita a espera de uma rota privada diante de indisponibilidade. O login público pode ser usado enquanto a restauração estiver pendente. Falha ou timeout oferecem feedback e deixam uma nova autenticação disponível. Login, logout e entrada demonstrativa invalidam o contexto anterior por `AbortController`; a publicação da sessão também verifica a identidade desse contexto. O REFACTOR 2 concentrou essa invalidação na store, separou a identificação do transporte com retry e substituiu a fila manual de callbacks por uma renovação compartilhada.

As regressões permanentes estão nos dois arquivos em `frontend/tests/browser/`. Execute `node --test frontend/tests/browser/*.test.mjs` com `SIGEX_BASE_URL`, `SIGEX_DEMO_URL` e `SIGEX_F03_URL` apontando para as variantes descritas abaixo. O módulo Playwright e o executável Chromium podem ser indicados com `SIGEX_PLAYWRIGHT_MODULE` e `SIGEX_CHROMIUM_PATH`. O caso do JWT salvo expirado foi acrescentado a partir da nova revisão. Nenhuma expectativa do RED original foi enfraquecida.

**R3 permanece mitigado operacionalmente.** Portas distintas de um mesmo host não isolam cookies. O teste permanente verifica que o cookie lembrado da F03 fica fora do escopo das variantes revisadas publicadas em hosts distintos. Na F07, avaliar nomes, Domain, Path, Secure, HttpOnly, SameSite e escopo de revogação dos cookies. O backend e seus parâmetros atuais não foram modificados nesta correção.

- Demonstração GREEN 2: `http://127.0.0.2:18049/login`. Escolha Marcadora A, Coordenadora A ou Administrador SETISD, sem senha.
- Institucional GREEN 2: `http://localhost:18050/login`. Conta mock `admin` / `admin`.
- F03 preservada: `http://127.0.0.1:18042/login`. Os ambientes anteriores também foram preservados.

O [relatório de dependências](AUDITORIA-DEPENDENCIAS-F04.1.md) permanece vigente, inclusive os riscos do recorte de produção antes da homologação para uso real. Os manifests e o lockfile são os mesmos de `d6ee42b`.

### Gates finais e nova revisão

A infraestrutura sintética anterior reproduziu os defeitos de R1 e R2. Na versão final, passaram 60/60 testes de domínio e regressão frontend, 24/24 casos Chromium (13 anteriores e 11 defensivos), 9/9 testes backend e os dez casos originais do RED. O ajuste apontado na nova revisão, renovação ao restaurar um JWT salvo que respondeu 401, tem cenário permanente. Typecheck, builds Docker de ambos os modos, Compose, auditor SETISD 11/11 e health checks passaram. Os seis fluxos Chromium no Docker preservaram o menu por perfil, o logout e os fluxos F01–F03 em 1280 e 390 px.

**Recomendação independente: Approve para homologação da F04.1.** R1 e R2 foram corrigidos nos cenários revisados. R3 segue mitigado por hosts distintos. Os endpoints e as proteções atuais do servidor permanecem no escopo preexistente. A validação em AD real, a autorização operacional definitiva e o tratamento dos alertas npm permanecem pendentes antes de uso real.

Arquivos desta correção: `frontend/src/stores/auth.ts`, `frontend/src/services/api.ts`, `frontend/src/router/index.ts`, `frontend/src/views/Login.vue`, `frontend/src/views/Configuracoes.vue`, `frontend/src/views/Pacientes.vue`, os dois testes Chromium e este SDD. HEAD permanece em `d6ee42b` na branch `feat/gestao-coordenacao`. As alterações aguardarão homologação manual e autorização final para o commit isolado.

O revisor executou separadamente os 11 cenários defensivos contra as variantes finais, com 11/11 aprovados. Na variante anterior, repetiu os casos originais de troca de identidade e login público com restauração pendente, ambos com as falhas esperadas por asserção.
