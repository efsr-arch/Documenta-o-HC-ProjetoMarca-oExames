# SIGEx-HC — contrato de entrega e backlog

Base auditada: `feat/integracao-inovacao`, commit `2227bb4`, árvore limpa, nenhum gitlink. A referência é o origin de efsr-arch. A pasta institucional contém o modelo SDD, autenticação AD/mock, Vue/Pinia, FastAPI, SQLAlchemy/SQLite e migrações de refresh. O exemplo de pacientes tem provedor separado. A aplicação SIGEx tinha telas Vue apoiadas em dados de demonstração locais.

| Escopo | Estado inicial observado | Critério de aceite da rodada |
|---|---|---|
| Issues 1, 2 | Implementadas com problema de typecheck no roteador | Build e navegação com identidade SETISD |
| Issues 4, 5, 6 | Parciais, filas demonstrativas e detalhe reutilizando tela da fila | Filas persistentes, busca, paginação, conferência e operação por item |
| Issue 7 | Parcial, prévia demonstrativa em branch local | Prévia descartável e lote idempotente com linhas em conferência |
| Issues 8, 9 | Parciais, histórico e relatórios sobre fixtures | Eventos persistentes, filtros, séries e exportação coerente |
| Issue 10 | Parcial, administração visual | Papéis locais e gestão com autorização no servidor |
| Agendas, preparos, conflitos | Não implementados para o SIGEx | Validar vaga e capacidade na confirmação e preservar acompanhamento |
| AD, captação e AGHU real | Dependência externa e homologação | AD reaproveitado, contratos de leitura e arquivos sem acesso institucional |
| Parâmetros clínicos e operacionais | Dependentes de homologação | Cadastros explícitos, origem e revisão, demonstração sintética |

O documento de processo atual confirma formulário, planilha, conferência, análise manual, consulta de vaga e agendamento manual. Os documentos antigos divergem sobre a ferramenta de formulário e descrevem automações que ficam fora deste incremento. O resumo de escopo confirma gestão de capacidade, conflitos e bloqueios. O ticket orienta o painel e o catálogo. Os quatro auxiliares foram inspecionados localmente. A amostra CSV confirmou 576 linhas, 493 solicitações, 14 sem prontuário, 556 pares solicitação/exame e 18 pares repetidos. A consulta fornece constantes de telefone, cidade e estado e carece de identificador inequívoco do item. O filtro temporal da consulta deve envolver os dois predicados de unidade entre parênteses se a janela se aplicar a ambos.

## Especificação do incremento

- A operação percorre entrada, conferência, fila, seleção de vaga, contato, aceite, confirmação, registro manual no AGHU, registro manual de envio e desfecho. Cada exame tem estado próprio.
- Confirmação e capacidade passam por uma transação local serializada. AGHU e WhatsApp são operados pelas profissionais. Cópias são locais ao navegador.
- Prioridade é operacional, versionada e calculada com três critérios configurados. Critérios desconhecidos ficam explícitos. Dias corridos servem à operação.
- Relatórios distinguem coortes por data da solicitação, eventos operacionais e disponibilidade planejada. Os dias do filtro são inclusivos em America/Recife.
- Nenhum cadastro sintético representa agenda, preparo ou regra clínica oficial.

## Arquitetura e trilha de dados

O frontend Vue usa as rotas do template e o cliente Axios institucional. O FastAPI aplica autorização antes da leitura, e revalida o vínculo ativo no banco dentro da transação de escrita para identidades AD e demonstrativas. Não há papel virtual de fallback para contas de demonstração sem vínculo. Cada mutação crítica cola estado e auditoria na mesma transação SQLite. `BEGIN IMMEDIATE` serializa confirmadoras antes de checar capacidade, e o índice parcial admite um compromisso ativo por item. A versão do item detecta uso de tela desatualizada. O recibo por chave de operação permite repetir uma requisição com a mesma intenção. A reserva interna começa na confirmação, pois o contato anterior é só uma proposta, e a capacidade é revalidada quando o paciente aceita. Cancelamento ou reagendamento encerra o compromisso e disponibiliza a capacidade para seleção manual. Os agendamentos anteriores permanecem consultáveis.

O cadastro local de item corresponde a uma ocorrência de exame. A apresentação agrupa exames pelo par prontuário e código da solicitação quando disponível. O prontuário identifica o paciente no escopo local dessa integração. Um pedido sem prontuário continua isolado até a conferência. A API de importação conserva ocorrências e candidatos, e encaminha diferenças a conferência sem mesclar nomes ou sobrescrever outro item. Fonte e hora de importação ficam no lote e no item. Reimportação usa resumo do conteúdo normalizado e a multiplicidade de linhas. Uma linha exatamente repetida pode ser um item legítimo. Sem identificador oficial, o SIGEx preserva ocorrências diferentes e retém ambiguidade em vez de escolher autonomamente. O redimensionamento de lotes sobrepostos com repetições indistinguíveis continua sujeito a conferência.

| Etapa | Mudança persistida |
|---|---|
| Entrada / conferência | Recepção, status `conferencia` ou `marcacao`, motivos e origem |
| Fila | `marcacao` ↔ `espera` com justificativa |
| Contato | Desfecho independente do estado da agenda, vinculado à vaga quando há aceite |
| Confirmação | `confirmada` com compromisso local, data, auditoria e aba de finalização |
| Marcação oficial | `agendada` após ação explícita, com conferência e identificador externo opcional |
| Envio | Registro explícito com versão de preparo efetivamente enviada |
| Acompanhamento | `realizada`, `ausencia` ou `cancelada`. Reagendamento encerra compromisso e devolve à fila |
| Auditoria | Atores, datas, operação, estado e justificativa, sem conteúdo da área de transferência |

A fonte AGHU tem precedência para identificação de exame e códigos conferidos. A captação registra declarações com confirmação humana. Correções operacionais conservam a evidência de entrada no histórico autorizado. Dados de agenda, catálogo, preparo e regras pertencem à coordenação. O adaptador SQL privado exige sessão dedicada, transação somente leitura, recorte explícito, limite de linhas e credencial de leitura aprovada. Nenhum fluxo HTTP chama o adaptador SQL. A consulta usa conjuntamente os grupos de unidade e o intervalo, sem uma janela fixa. É necessário homologar o fuso da coluna de origem, as junções, os padrões de unidade e um identificador estável de item com a SETISD.

## Dados de entrada

O [dicionário de dados e precedência das fontes](SIGEX_DADOS.md) contém o contrato do CSV, o mapeamento da captação, as evidências de origem e a entrada complementar manual.

## Prioridade

A configuração contém pesos inteiros de 0 a 100, total 100, e categorias com valores de 0 a 100. A contribuição de um critério conhecido corresponde ao valor multiplicado pelo peso e dividido por 100. A soma é arredondada para duas casas. Um critério com peso zero contribui zero. Sem evidência de um critério ativo, o resultado é indisponível, com as contribuições conhecidas visíveis. A ordenação padrão usa pontuação decrescente, data original crescente e ID crescente. Vagas de curta antecedência têm opção explícita de privilegiar a contribuição de localização já configurada. A simulação compara a proposta à configuração vigente e conta mudanças na pontuação das pendências. A publicação e o recálculo são operações distintas. Os resultados anteriores ficam nos eventos por item.

## Indicadores e filtros

| Indicador | Fonte e semântica |
|---|---|
| Solicitações na origem e itens solicitados | Data original, solicitações distintas por código e prontuário; a contagem de itens preserva múltiplos exames |
| Itens recebidos | `imported_at`, data de recepção interna |
| Situação atual / estoque final | Estado atual separado do último estado do item registrado antes do fim exclusivo |
| Aceites e registros AGHU | Data de confirmação interna e data do registro AGHU, respectivamente |
| Previsão atual | Data da vaga para compromissos com registro AGHU ainda contabilizados no estado atual |
| Realizações, ausência, cancelamento e reagendamento | Data do desfecho do agendamento e status de encerramento |
| Comparecimento e ausência | Cada desfecho dividido pela soma de comparecimentos e ausências no período. Sem denominador, valor indisponível |
| Espera e tempo até registro | Média e mediana de dias da data original à agenda de exames realizados; média do tempo da data original ao registro AGHU |
| Preparos e volume de contatos | Data do envio explícito e data do evento de contato |
| Capacidade local e ocupação histórica | Soma da capacidade das vagas operacionais do recorte por data/horário. Ocupação é calculada no início da vaga usando `confirmed_at` e `closed_at` no intervalo semiaberto `[confirmed_at, closed_at)`; encerramentos posteriores ao início não apagam capacidade já consumida. Ausência de capacidade deixa a taxa indisponível |
| Livre e reaproveitado | Capacidade disponível menos compromissos. Reaproveitamento conta compromissos marcados como reutilizados quando confirmados |
| Exame e unidade | Itens com data de solicitação no período por exame e unidade solicitante |
| Evolução | Dia, semana iniciada na segunda-feira, mês ou ano, conforme extensão do intervalo |

A filtragem por unidade é da origem solicitante. Capacidade por serviço executante é outra dimensão, portanto a capacidade atribuível fica indisponível ao filtrar a origem. Os relatórios por padrão são agregados. A exportação CSV neutraliza fórmulas, e o PDF gera páginas com metadados e tabelas do mesmo recorte. As fichas individuais são consultadas sob o papel operacional. Não se reconstrói a ocupação histórica a partir da ocupação atual. O fuso é `America/Recife`, e o fim do intervalo é a meia-noite seguinte à data final.

## Papéis e homologação

Marcadoras registram operação (conferência, fila, agenda, contato, finalização e acompanhamento). A coordenação consulta operação, gere capacidade, publica prioridade, valida preparos, mantém regras e exporta indicadores agregados. Administradores técnicos mantêm contas e consultam a trilha de segurança. A identidade institucional utiliza AD e inscrição ativa no SQLite. Operações negadas no servidor independem do menu. A sessão SIGEx usa um token curto de 30 minutos por aba. Produção exige AD e chave forte, sem demo. Homologar transporte TLS com a SETISD, disco e backups AES-256, recuperação, gestão de segredos, retenção, escopo por unidade, cadastros oficiais e revisão de privacidade antes de dados reais.

## Checkpoints de entrega

| Critério | Estado e evidência |
|---|---|
| Repositório correto e documentação | Validados por remoto, histórico, issues 1–10, inspeção dos diagramas e quatro auxiliares |
| CSV original | Validado em `test_sigex_intake.py`, incluindo `data_solicitao` e milissegundos |
| Planilha de captação | Implementada com mapeamento explícito. Cabeçalhos reais aguardam homologação |
| Adaptador AGHU | Preparado para leitura com `sigex_aghu_readonly.py`. Conexão, esquema e chave estável aguardam homologação |
| Persistência de importação | Validada por multipart, concorrência, replay e reabertura do SQLite |
| Conferência de inconsistências | Validada no parser e no detalhe do item. Duplicidades ambíguas seguem decisão humana |
| Múltiplos exames | Validados com repetição de código de solicitação e preservação de ocorrências |
| Entradas, importação e complementação manual | Validadas por API, navegação e histórico. O descarte de prévia preservou a fila |
| Detalhes da Solicitação | Validado no Chromium com exames irmãos, conflitos, ações, critérios e finalização |
| Fila de Marcação | Validada com dados persistidos, filtros e ordenação. Faixa etária depende de informação confiável |
| Fila de Espera | Validada com movimentação, cancelamento e reoferta manual. Histórico conserva a data original |
| Função de prioridade | Validada no backend com pesos, categorias, ausências explícitas e contribuições |
| Simulação | Validada no navegador e na API com impacto agregado |
| Versionamento | Rascunho, publicação, comparação e recálculo documentados e disponíveis. Validação institucional pendente |
| Agendas | Validadas em API e tela de gestão com data prevista, origem e unidade executante |
| Capacidade | Validada em concorrência de duas marcadoras para a última vaga |
| Gestão de vagas | Cadastro, bloqueio, reabertura e período filtrável. Disponibilidade oficial é conferida no AGHU |
| Conflitos | Validados por testes de sobreposição e pelo bloqueio no navegador |
| Regras configuráveis | Validadas com regras sintéticas, avisos e bloqueios. Conteúdo institucional pendente |
| Reaproveitamento | Validado em API e navegador após cancelamento |
| Contato WhatsApp | Registro manual validado na operação. Canal e contatos reais dependem de autorização |
| Aceite do paciente | Validado e vinculado a uma vaga específica |
| Painel de finalização | Validado no fluxo de confirmação, com foco no painel |
| Aba AGHU e cópia de campos | Validadas em Chromium. Formato de colagem no AGHU depende de homologação |
| Aba e cópia de preparo | Validadas com o preparo do exame correto. Cópia sem persistência de envio |
| Marcação manual realizada | Validada como operação distinta do aceite, com conferência explícita e referência opcional |
| Envio de preparo | Validado como operação explícita vinculada à versão publicada |
| Cancelamento | Validado em navegador, com liberação da capacidade local |
| Reagendamento | Validado em teste transacional com preservação do agendamento anterior |
| Comparecimento | Validado em navegador após o horário da vaga |
| Não comparecimento | Transição e rejeição antes do término validadas em Pytest. Sem desfecho positivo no roteiro de navegador |
| Histórico | Histórico de itens e agendamentos preservado, consulta temporal e por evento |
| Auditoria | Autor, operação, estados, data, versão e origem operacional auditados. Política institucional de retenção pendente |
| Visão Geral | Integrada a estoque atual e fatos do período |
| Filtros temporais | Validados em limites inclusivos, fuso e filtros unilaterais. Combinações avançadas variam por tela |
| Relatórios dinâmicos | Validados com dados persistidos e ocupação histórica reconstruída pelos tempos de confirmação/encerramento. Comparação de período e exportação filtrada cobertas por regressões |
| Gráficos conectados | Validado no navegador que o recorte modifica a série apresentada |
| CSV | Validado em API e navegador com recorte e neutralização de fórmulas |
| PDF | PDF paginado validado com recorte, indicadores e tabelas. Sem gráfico impresso |
| Administração | Gestão de papéis, prioridade, catálogo, preparos, regras, vagas e agendamentos. Integrações dependem de homologação |
| Autenticação | Login dos três perfis demonstrativos validado em Docker/Chromium. AD em LDAPS preparado e pendente de validação institucional |
| Autorização | Papéis separados no backend e testes de acesso negado. Escopos institucionais mais finos pendentes |
| Banco de dados | Alembic e SQLite validados, com integridade referencial e transações. Criptografia em repouso depende de implantação homologada |
| Persistência após recarga | Validada no navegador |
| Persistência após reinicialização | Validada no FastAPI e no Docker após login e reconsulta |
| Seed de perfis demonstrativos | Idempotente; insere somente associações ausentes, preserva perfis existentes e não reativa conta inativa |
| Backend e frontend integrados | Validados por OpenAPI, suites e navegador |
| Impeccable | Contexto e detector local usados. Inspeção visual sobre capturas sintéticas |
| Identidade institucional | Menu, paleta, versão e componentes SETISD preservados |
| Acessibilidade e responsividade | Teclado, foco e 390 px validados no fluxo. Cobertura WCAG e leitores de tela ainda parciais |
| Testes automatizados | Pytest, Node, Playwright e auditor institucional executados |
| Build | Vue typecheck e Vite aprovados. Lint e formatador globais não configurados no projeto |
| Docker | Imagem construída, serviço saudável, login e persistência verificados |
| Validação visual | Capturas sintéticas do conflito, finalização, preparo, viewport móvel e relatórios |
| Revisão independente | Revisões de importação, agenda e interface, com correções e nova execução |
| Documentação, manuais e pendências | [Relatório](../RELATORIO_ENTREGA.md), [marcadoras](../MANUAL_MARCADORAS.md), [coordenação](../MANUAL_COORDENACAO.md) e [dados](SIGEX_DADOS.md) |
