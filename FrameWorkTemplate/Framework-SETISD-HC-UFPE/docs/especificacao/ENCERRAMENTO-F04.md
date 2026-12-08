# Encerramento da F04 · Gestão da coordenação e controle de acesso

**Escopo aprovado:** demonstração local com dados e identidades sintéticos. A homologação manual da F04.6, a revisão independente e a revisão integrada foram aprovadas pela equipe. O objetivo da fase foi demonstrar a gestão setorial de acesso, equipe, preparos e prioridade, com integração aos fluxos operacionais já entregues. Validação institucional e uso real permanecem pendentes.

## Entregas e aceites

Base da fase: F03 em `d6ee42b`. Os registros por incremento preservam os contratos e as evidências de RED, GREEN, REFACTOR e revisão. A tabela consolida o aceite e o histórico de implementação, em ordem.

| Incremento | Commit | Aceite demonstrativo |
| --- | --- | --- |
| F04.1 · Perfis, permissões e navegação | `3ac34a7` | Menu e rotas derivados da sessão ativa. Separação entre operação setorial, coordenação e administração técnica. [SDD geral](SDD-F04.md) |
| F04.2 · Solicitação de acesso | `287ca5d` | Formulário público, deduplicação e confirmação neutra. Pedido pendente não concede acesso. [SDD F04.2](SDD-F04.2.md) |
| Complemento · Login individual e isolamento | `4c45fe3` | Login por usuário e senha na tela SETISD, perfil derivado do vínculo ativo. A demo não restaura nem renova a sessão institucional. [SDD do login](SDD-login-demonstrativo.md) |
| F04.3 · Aprovação e recusa | `74a98ac` | Decisão setorial, revisão e trilha. Aprovação concede vínculo de Marcadora para identidade verificada. Recusa preserva o registro sem conceder vínculo. [SDD F04.3](SDD-F04.3.md) |
| F04.4 · Gestão da equipe | `3d7f336` | Consulta, desativação, reativação com novo login e redistribuição explícita de atribuição verificável. A autoria anterior permanece associada à identidade original. [SDD F04.4](SDD-F04.4.md) |
| F04.5 · Preparos versionados | `7cec09d` | Rascunho, autorização sintética, publicação e desativação. A F03 copia a versão vigente do item com aviso demonstrativo. [SDD F04.5](SDD-F04.5.md) |
| F04.6 · Prioridade configurável | `2a1db94` | Simulação sem mutação, publicação com revisão e motivo, pontuação e ordenação das filas elegíveis. [SDD F04.6](SDD-F04.6.md) |

## Arquitetura da entrega

O Vue reutiliza o login, o layout e os componentes SETISD. A variante demonstrativa é habilitada explicitamente no build e mantém a sessão sem JWT em memória. Na variante institucional, o fluxo AD/mock e os endpoints existentes do FastAPI continuam separados. O ambiente de encerramento usa autenticação mock com SQLite próprio e AGHU desativado.

A política de capacidades da F04.1 combina perfil, vínculo ativo e setor. Roteador e stores usam a mesma política para acesso direto e comandos. As stores Pinia compartilham a identidade de sessão e os registros da SPA. Pedidos, decisões, vínculos, redistribuições, preparos e pesos registram revisões e eventos locais nas mutações aplicáveis. A fila recebe a projeção autorizada do setor, com a responsável atual e a prioridade, preservando protocolos, estados, itens e autores de operações passadas.

### Matriz final de permissões

| Capacidade na demonstração | Marcadora | Coordenadora | Administrador SETISD |
| --- | --- | --- | --- |
| Visão geral operacional, filas, detalhes, importação e histórico | Próprio setor | Próprio setor | — |
| Consulta e cópia do preparo vigente, leitura da prioridade | Próprio setor | Próprio setor | — |
| Coordenação e relatórios gerenciais | — | Próprio setor | — |
| Decisão de acesso, equipe e redistribuição | — | Próprio setor | — |
| Configuração de preparos e prioridade | — | Próprio setor | — |
| Administração técnica, indicadores agregados e provisionamento de coordenadora | — | — | Autorizado pelo perfil técnico |

**Solicitar acesso** é público na demo e exige sessão encerrada. O SETISD técnico não herda acesso operacional. O mock institucional preserva suas permissões técnicas preexistentes, sem conceder capacidades clínicas ou operacionais da demonstração.

### Acesso e ciclo de vida dos vínculos

Solicitações registram origem pública, revisão inicial e identidade declarada. A decisão exige coordenadora do setor, estado pendente e revisão vigente. A aprovação verifica identidade, e-mail, identificação funcional e lotação no diretório sintético antes de criar exatamente um vínculo ativo de Marcadora. A recusa exige motivo e permanece no histórico. A confirmação pública é neutra para evitar enumeração.

A equipe utiliza a mesma coleção de vínculos do login. Desativar ou reativar exige revisão, setor, motivo e confirmação. A desativação bloqueia novos logins no estado demonstrativo. A reativação exige novo login. A trilha conserva autora, horário, motivo e estados anterior e posterior. Na redistribuição, a coordenadora seleciona uma marcadora ativa do próprio setor e confirma uma atribuição aberta com revisão vigente. Apenas a responsável atual muda. O protocolo sintético `000134` tem identificação de vínculo verificável. Rótulos legados sem identificação suficiente ficam fora da operação.

### Preparos e prioridade

O catálogo de preparos parte da F03 e separa os registros por setor, origem, código e contexto. Cada rascunho tem ID, número da versão, texto literal, autoria, fonte e motivo. O fluxo passa por solicitação de validação, autorização sintética e publicação explícita. A desativação preserva o histórico e deixa o exame sem versão vigente. A declaração sintética de ausência de necessidade é distinta da ausência de preparo. A F03 consulta cada item pela sua chave e compartilha com a prévia o formatador de texto e o aviso demonstrativo.

A prioridade usa `P = (S × wS + L × wL + E × wE) / 100`. A demonstração aceita notas normalizadas de 0 a 100 e pesos inteiros não negativos que somem 100%. Peso zero desconsidera o critério. Dado ausente com peso positivo deixa a nota incompleta. O cálculo acumula parcelas em escala decimal e ordena antes da apresentação visual em até duas casas. Dias corridos permanecem informativos. A fila usa a maior nota completa do protocolo, preserva as notas individuais, sinaliza itens incompletos e mantém o desempate demonstrativo por ordem de entrada e ID. Os dados conhecidos do CSV AGHU não sustentam a normalização dos critérios.

A simulação é somente leitura. A publicação exige confirmação, motivo e revisão atual. O registro mantém uma versão vigente por setor com pesos, regra sintética, autora, horário, motivo e resultados elegíveis anteriores e posteriores. As filas projetam a nova versão sem reescrever dados operacionais, resultados congelados ou histórico.

## Revisões independentes

As recomendações finais registradas nos SDDs foram **Approve** para o escopo demonstrativo. Na F04.1 e no complemento de login, a revisão confirmou a correção de R1 (identidade e grupos revalidados após renovação), R2 (restauração recuperável e proteção de contexto) e a mitigação operacional de R3 por hosts distintos. F04.2 e F04.3 consolidaram revisão inicial, rota, fuso e trilha. A F04.4 corrigiu a referência de sessão durante alterações de outro vínculo. A F04.5 fechou a associação em contexto desconhecido e a duplicação de rascunhos. A F04.6 corrigiu o desempate de notas decimalmente iguais e sinalizou comparações sem evidências suficientes.

## Validação do checkpoint de encerramento

Os gates foram repetidos em uma cópia exportada de `2a1db94`, sem usar o `.env` ou o banco do worktree. O commit de documentação preserva o mesmo código.

| Gate | Resultado |
| --- | --- |
| Suíte frontend | **96/96**, incluindo filtros da F01, importação e paginação da F02, consulta e cópia da F03 e domínio da F04 |
| Suíte Chromium | **46/46**, incluindo jornada integrada da F04 na mesma SPA, R1, R2, R3 e fluxos em 1280 e 390 px |
| Suíte backend | **9/9**, com seis avisos de depreciação preexistentes |
| Typecheck e builds | `vue-tsc` e builds Docker das variantes demonstrativa e institucional aprovados |
| Compose e saúde | Serviços consolidados em execução, saúde `healthy`, SQLite conectado e AGHU desativado. Responderam também as 11 referências anteriores consultadas |
| Ativos institucionais | Varredura sem o módulo de autenticação demo e sem as senhas sintéticas verificadas |
| Conformidade e Git | Auditor SETISD **11/11 (100%)** e `git diff --check` aprovados |

Na jornada integrada, a candidata aprovada entra após reativação, recebe a atribuição redistribuída, copia o preparo publicado e encontra `000134` em primeiro com **100/100**. A candidata recusada e a profissional desativada permanecem bloqueadas. O histórico preserva a autora da operação anterior e o perfil SETISD mantém o acesso técnico separado.

## Homologação dos ajustes complementares

A equipe aprovou a demonstração da F04 e os ajustes complementares. Execute `./dev.sh` e abra [a demonstração](http://127.0.0.14:5173/login). A partida foi verificada em cópia limpa, com instalação pelos lockfiles, hot reload, SQLite temporário e encerramento por Ctrl+C. O modo institucional de desenvolvimento é explícito em `./dev.sh --institutional`.

O catálogo aceita cadastro manual e incorpora exames de importações confirmadas. A publicação preserva a chave de origem, código e contexto e o histórico de versões. A equipe da Coordenadora A inclui as Marcadoras A e B e a Marcadora inativa. A Marcadora C mantém o cenário de isolamento do setor B.

Os últimos resultados aprovados foram **98 frontend**, **48 Chromium**, **9 backend** e **SETISD 11/11**, com typecheck, builds Docker das duas variantes e health checks aprovados. Os fluxos de equipe, preparos e prioridade foram conferidos em 1280 e 390 px. Os 15 alertas de dependências já constavam no relatório da F04.1.

## Ambiente e roteiro

| Variante | Endereço | Porta | Serviço Compose |
| --- | --- | --- | --- |
| Demonstração | [Abrir login](http://127.0.0.12:18113/login) | `18113` | `sigex-f04-final-demo-1` |
| Institucional mock | [Abrir login](http://127.0.0.13:18114/login) | `18114` | `sigex-f04-final-institucional-1` |

| Identidade exclusivamente sintética | Usuário | Senha |
| --- | --- | --- |
| Marcadora A · setor A | `marcadora01` | `marcadora123` |
| Marcadora B · setor A | `marcadora02` | `marcadora123` |
| Marcadora C · setor B | `marcadora03` | `marcadora123` |
| Coordenadora · setor A | `coordenadora` | `coord123` |
| Administrador demonstrativo e conta técnica institucional mock | `admin` | `admin` |
| Marcadora inicialmente inativa | `inativa` | `senha-demo` |
| Identidade inicialmente sem vínculo para aprovação | `sem-vinculo` | `senha-demo` |
| Identidade inicialmente sem vínculo para recusa | `recusa-demo` | `recusa123` |

1. Na demonstração, confirme que `sem-vinculo` e `recusa-demo` ficam bloqueadas. Abra **Solicitar acesso** e envie dois pedidos no setor A, para as identificações `demo-sem-vinculo` e `demo-acesso-recusado`, com os respectivos e-mails em `hc.example`. Envie um pedido sintético adicional no setor B. Use sempre **Voltar ao login** e **Sair** do aplicativo, na mesma aba.
2. Entre como coordenadora. Em **Solicitações de acesso**, confira os dois pedidos do setor A. Aprove o primeiro e recuse o segundo com motivo. Verifique autoria, horário e ausência do pedido do setor B. O reenvio público mantém a confirmação neutra.
3. Em **Equipe**, desative o vínculo aprovado, saia e verifique o bloqueio de `sem-vinculo`. Volte como coordenadora e reative o vínculo com motivo. Confira as transições no histórico. Desative a Marcadora A e redistribua explicitamente **000134** para a profissional reativada.
4. Em **Preparos dos exames**, busque `demo-tomografia`. Digite texto de ensaio sintético com duas linhas e uma linha em branco. Informe fonte e motivo. Confira a prévia e teste a cópia. Salve um rascunho, encaminhe à validação, aplique autorização sintética e publique explicitamente.
5. Em **Configuração de prioridade**, simule pesos `100/0/0` e valores sintéticos `100/0/0`. Confira 34 → 100 no simulador e 2 → 1 para **000134** na fila de marcação. Revise e publique com motivo. Confira a versão anterior no histórico.
6. Saia. Confirme que a candidata recusada e a Marcadora A desativada continuam bloqueadas. Entre como `sem-vinculo` e verifique **000134** em primeiro com **100/100**, nova responsável e situação preservada. Copie o preparo e compare com a prévia, incluindo o aviso. Confira no histórico a autoria de **Marcadora A** no evento anterior. As rotas da coordenação devem retornar acesso negado.
7. Entre como SETISD demonstrativo e confira o acesso técnico e agregado e o bloqueio das rotas operacionais. Na variante institucional mock, confirme que as telas de configuração sinalizam indisponibilidade e que a sessão lembrada fica no escopo do seu host.

## Pendências e fases responsáveis

| Pendência | Tratamento previsto |
| --- | --- |
| Estado em memória. Recarregar, fechar ou abrir outra aba inicia uma demonstração independente. Abas e sessões simultâneas não compartilham o estado | F07.1, F07.3 e F07.4, com persistência, migrations e fonte de dados compartilhada |
| Autorização efetiva por endpoint e recurso, autenticação institucional, revogação de sessões, proteção do formulário público | F07.2 |
| Escopo, atributos e ciclo definitivo dos cookies. Hosts loopback distintos mitigam R3 na homologação | F07.2 e F07.6, conforme infraestrutura institucional |
| Concorrência transacional e auditoria durável | F07.1 para transações e restrições, F07.6 para trilha e segurança, com aplicação nas operações de cada incremento da F07 |
| Conferência das atribuições legadas e redistribuição transacional | F07.3, com validação de identidade dos registros e revisão da equipe operacional |
| Aprovação clínica oficial dos preparos. Fontes, responsáveis e protocolo institucional ainda precisam ser confirmados | Validação do Hospital e integração na F07.4 |
| Fontes institucionais de SID, localização e especialidade. Homologação da normalização, elegibilidade, agrupamento e desempate | Validação do Hospital e centralização na F07.4. Regras de capacidade e incompatibilidades seguem na F08 |
| 15 alertas preexistentes de dependências, 13 altos e 2 moderados na árvore completa | Revisão própria de dependências e validação de segurança antes de uso real, no contexto da F07.6. [Relatório de dependências](AUDITORIA-DEPENDENCIAS-F04.1.md) |

## Próxima fase · F05

A F05 prevê contato manual e aceite por item com proposta de data e horário, painel reabrível em duas abas para dados mínimos do AGHU e preparo vigente, e registro separado de marcação realizada e preparo enviado. Inclui reagendamento, cancelamento motivado e desfechos, com histórico por item. Reutiliza os contratos de importação e associação de itens da F02, o preparo e a cópia da F03/F04.5, o vínculo da operadora da F04 e a situação de fila. Dependem de validação os campos mínimos, o formato de cópia, os estados operacionais e a disponibilidade real de vaga. A marcação no AGHU e o contato pelo WhatsApp permanecem manuais. A F05 ainda não foi iniciada.
