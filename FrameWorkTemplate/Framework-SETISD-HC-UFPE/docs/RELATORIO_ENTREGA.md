# SIGEx-HC — relatório de entrega

## Estado inicial

O trabalho partiu da branch `feat/integracao-inovacao` em `2227bb4`, com a árvore limpa. O remoto coincide com o repositório do G5 indicado. As issues públicas 1 a 10 estavam fechadas. A análise funcional usou o código e não presumiu conclusão pela situação das [issues](https://github.com/efsr-arch/Documenta-o-HC-ProjetoMarca-oExames/issues). O código continha a navegação e o layout institucional e telas de visão geral, filas, entradas, histórico, relatórios e administração. Essas telas usavam principalmente dados demonstrativos. O backend atendia aos exemplos do framework. O build falhava pelo import sem uso de `EmConstrucao` no roteador. A migração antiga de refresh removia a tabela mesmo que ela contivesse registros. O SQLite operacional e as regras de agenda ainda precisavam ser implantados.

Os quatro auxiliares foram avaliados localmente. Foram usados a estrutura do ticket, o objetivo do resumo, o contrato e as contagens do CSV, e as junções e predicados do SQL. Nenhum arquivo auxiliar foi adicionado ao Git. O processo de captação divulgado no material usa formulário e planilha, e a marcação oficial é feita no AGHU. O C4 de contêineres tratava backend e banco como hipóteses. A entrega concretizou essas caixas no monólito institucional Vue/FastAPI com SQLite. O AS-IS registrava entrada excedente por descompasso entre formulário e vaga e retrabalho de transcrição. A fila de espera e a verificação de vaga endereçam o primeiro ponto. O painel de cópia endereça o segundo. A documentação anterior continha automação de mensageria e agendamento direto como propostas. A implementação segue as responsabilidades desta entrega, com operação manual nos sistemas institucionais.

## Implementação por módulo

| Módulo | Entrega |
|---|---|
| Entrada e origens | `sigex_intake.py` nas camadas router/controller/model, provedor local, CSV e entrada complementar. Prévia, confirmação, histórico por linha e evidência de origem |
| Operação | `sigex_workflow.py` nas camadas router/controller/model e schemas. Agenda, capacidade, catálogo, versões de preparo, regras, verificação de conflitos, marcação e histórico |
| Gestão | `sigex_management.py`, `sigex_reports.py` e `sigex_local.py`. Busca e paginação, versão da prioridade, relatórios, CSV/PDF, papéis e auditoria |
| Interface | `SigexQueue`, `SigexIntake`, `SigexItem`, `SigexAdmin`, `SigexMonitor` e `DateRange`. Rotas integradas com o menu e a paleta SETISD |
| AGHU | `sigex_aghu_readonly.py` e `solicitacoes_aghu.sql` para leitura autorizada. O adaptador de exportação CSV funciona sem rede institucional |
| Infraestrutura | `b6480475312e` cria ou reconcilia armazenamento de sessão, auditoria e domínio. Inicialização no Docker aplica Alembic. SQLite montado em diretório persistente |
| Testes | `test_sigex_intake.py`, `test_sigex_workflow.py`, `test_sigex_management.py`, teste de cópia frontend e `sigex-browser.mjs` |

### Superfícies de API

A documentação OpenAPI fica em `/docs`. As rotas de operação têm prefixo `/api/sigex`.

- `/importacoes`, `/importacoes/previa`, `/importacoes/manual`, `/importacoes/{id}` e `/importacoes/item/{id}/origens`
- `/items/search`, `/items/{id}`, `/items/{id}/criteria`, `/items/{id}/check-slot`, `/items/{id}/actions`, `/items/{id}/bookings` e `/items/{id}/finalization`
- `/exams`, `/slots`, `/slots/{id}`, `/slots/{id}/candidates`, `/bookings`, `/preparations` e `/rules`
- `/priority`, `/priority/simulate`, `/priority/{id}/publish`, `/priority/recalculate` e `/priority/categories`
- `/overview`, `/reports`, `/events`, `/session` e `/memberships`

## Design e revisão

A estrutura de navegação e a paleta originais permanecem reconhecíveis. As telas operacionais usam tabelas compactas, ações contextualizadas, formas responsivas e estados de vazio, carregamento e erro. A finalização usa navegação por teclado nas duas abas e confirma cópia sem gravar o conteúdo na auditoria. Impeccable 4.12.0 foi aplicado à direção de interface operacional e ao detector sobre os arquivos Vue alterados. O detector sobre as telas principais retornou zero ocorrências na varredura de código. O Chromium com Playwright exercitou o layout desktop e o preparo com 390 px. A verificação manual das capturas conferiu hierarquia, sobreposição, foco e legibilidade no fluxo principal. Revisões independentes de dados, operação e frontend encontraram e orientaram correções em fuso, interpretação de capacidade, estado histórico, compatibilidade do SQLite, controle de acesso, associação do preparo e cabeçalhos da interface.

## Resultados e roteiro

| Verificação executada | Resultado |
|---|---|
| `alembic upgrade head` e `alembic check` em SQLite vazio | Revisão `b6480475312e` aplicada e sem divergência entre modelos e esquema |
| `python -m pytest -q` | 32 passaram. Dois avisos de depreciação de dependências LDAP |
| `npm test --prefix frontend` | 7 arquivos executados com êxito. Execução com listagem individual em Node 22 contou 26 testes |
| `npm run typecheck --prefix frontend` e `npm run build --prefix frontend` | TypeScript e Vite 6.4.6 passaram, com 462 módulos transformados |
| `npm audit` | Zero vulnerabilidades após atualizações compatíveis e substituição do adaptador Zod vulnerável na página de exemplo |
| `python audit_framework.py .` | 11/11 pilares |
| `git diff --check` e compilação Python | Sem problemas detectados. Lint e formatador globais não estavam configurados |
| `docker compose config --quiet`, build, subida e reinicialização | Container saudável. Criação e recuperação de um item sintético após reinício e reconstrução |
| `node tests/sigex-browser.mjs` | Jornada completa sintética, sem falhas de console/rede no trecho observado, com entrada manual e origem conferidas |

Capturas e exportações da rodada final em [evidências sintéticas](/tmp/sigex-browser-ypIjk9), incluindo desktop, 390 px, CSV e PDF filtrados.

### Correção da falha de perfil no login demonstrativo

A causa foi a divergência de identidade entre o login mock herdado e a autorização SIGEx. O framework aceitava `admin/admin`, mas emitia um token sem `sigex_provider`; o SIGEx exige identidade de demonstração ou AD e uma associação ativa em `sigex_memberships`. Além disso, a inicialização anterior não criava membros demonstrativos persistidos. O login funcionava, enquanto `/api/sigex/session` respondia 403 e o frontend limpava a sessão.

A correção mantém autorização ativa: o provedor mock só aceita as contas fixas quando `ENV=development` e `SIGEX_DEMO=1`, emite a identidade SIGEx esperada, e o endpoint de login exige perfil ativo no banco. Na inicialização local, o seed cria somente associações ausentes e registra auditoria; não substitui perfis existentes nem reativa usuários inativos. Uma revisão independente encontrou e corrigiu um fallback legado que concedia papéis virtuais sem associação ativa. Todas as identidades demo agora passam pela consulta ao vínculo no banco, e mutações revalidam esse vínculo dentro da transação, inclusive para demo. `admin` tem acesso aos indicadores agregados da Visão Geral e mantém o bloqueio de dados operacionais de pacientes. A entrada de demonstração permanece indisponível em produção. A coordenadora e a marcadora usam os escopos próprios do perfil.

Credenciais estritamente demonstrativas: `admin/admin` (administrador), `coordenadora/coordenadora` (coordenadora) e `marcadora/marcadora` (marcadora). Não as habilite em ambientes institucionais ou de produção.

Evidências da correção: 37 testes backend passaram, incluindo login, perfil, RBAC, seed repetido, preservação de conta inativa, rejeição de identidade legada e revogação durante operação concorrente; 26 testes frontend passaram; Vue typecheck e build Vite passaram. A auditoria npm final retorna zero vulnerabilidades. Axios/Vue e ferramentas compatíveis receberam correções; Vite e vue-tsc passaram para versões corrigidas suportadas pelos plugins atuais, e o exemplo institucional de formulário migrou para validação nativa do VeeValidate para remover o Zod 3 vulnerável. O E2E Chromium executou importação, fluxos do painel de finalização, exportação filtrada e comparação de períodos, além do login de cada papel e negação de acesso ao administrador na fila. O container com SQLite persistente foi reconstruído e reiniciado; os três perfis fizeram login no navegador após o reinício. Os endpoints retornaram 200 para `/session` e `/overview` para os três, 403 para a fila de admin e relatórios da marcadora, e 200 para relatórios da coordenação. Capturas e exportações sintéticas desta rodada: [evidências E2E](/tmp/sigex-browser-mQOKLu).

### Execução manual no Fedora Linux

Na pasta `FrameWorkTemplate/Framework-SETISD-HC-UFPE`, com Docker Engine e Compose plugin instalados:

```bash
mkdir -p .local-demo/data
chmod 700 .local-demo .local-demo/data
printf 'ENV=development\nSIGEX_DEMO=1\n' > .local-demo/demo.env
chmod 600 .local-demo/demo.env
export SIGEX_ENV_FILE="$PWD/.local-demo/demo.env"
export SIGEX_DATA_DIR="$PWD/.local-demo/data"
docker compose -p sigex-demo up --build --wait -d
curl --fail http://127.0.0.1:8000/api/health
```

Abra `http://127.0.0.1:8000` e use uma das três contas demonstrativas acima. A Visão Geral e as filas começam vazias; utilize somente dados sintéticos. Para comprovar a persistência, saia e execute `docker compose -p sigex-demo restart`; depois teste os três logins de novo. Encerre com `docker compose -p sigex-demo down` (os dados ficam em `.local-demo/data`). Para apagar a demonstração inteira, remova esse diretório somente após preservar os dados que deseja manter.

Execute os passos do [README](../README.md). A sequência para demonstração está nos manuais da [marcadora](MANUAL_MARCADORAS.md) e da [coordenação](MANUAL_COORDENACAO.md). Para executar a sequência ponta a ponta automática com Playwright instalado fora do projeto:

```bash
npm run build --prefix frontend
sigex_browser_tools="$(mktemp -d)"
npm install --prefix "$sigex_browser_tools" --no-save playwright
"$sigex_browser_tools/node_modules/.bin/playwright" install chromium
SIGEX_PLAYWRIGHT_MODULE="$sigex_browser_tools/node_modules/playwright/index.mjs" node tests/sigex-browser.mjs
```

O navegador recebe exclusivamente registros sintéticos. O teste importa, descarta prévia, confere itens, configura e simula prioridade, detecta conflito, verifica alternativa, registra contato e aceite, abre as abas, copia sem efeitos operacionais, registra AGHU e preparo, cancela e reaproveita vaga, valida período e exportações, reinicia a aplicação e registra comparecimento. Ele produz capturas e exportações no diretório de evidências impresso no final.

## Pendências e aceite

A [matriz de aceite](especificacao/SIGEX.md#checkpoints-de-entrega) associa requisitos às verificações; o [dicionário](especificacao/SIGEX_DADOS.md) detalha origem, tipos, reconciliação e ausências. A rodada completou a comparação de períodos, a ocupação histórica, a validação de três perfis no Docker e zerou os advisories do npm. Permanecem dependências de homologação de acessibilidade abrangente, integração autenticada institucional, mapeamento do Forms, identificador estável AGHU, capacidade oficial, parâmetros assistenciais e infraestrutura criptografada. Localização, contato e especialidade requerem evidência confirmada; dados de demonstração não servem para decisão clínica ou contato.

## Git e checkpoints

A entrega ficou na árvore de trabalho de `feat/integracao-inovacao`. Nenhum commit, push, merge ou PR foi realizado. Sugestões para agrupar a revisão:

1. `fix(framework): preservar migrações e reforçar a autenticação local`
2. `feat(intake): persistir importações, conferência e origem por item`
3. `feat(agenda): aplicar capacidade, conflitos e fluxo de marcação auditável`
4. `feat(gestao): configurar prioridade e exportar indicadores filtrados`
5. `feat(ui): conectar a operação ao layout SETISD`
6. `test(sigex): validar jornada sintética, persistência e exportações`
7. `docs(sigex): registrar contratos, manuais e homologação`
