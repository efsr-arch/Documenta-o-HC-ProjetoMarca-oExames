# Refatoração da interface do SIGEx-HC com Impeccable

Este documento registra a refatoração feita na branch `refactor/ui-impeccable` do SIGEx-HC, sistema interno de apoio à marcação de exames do Hospital das Clínicas da UFPE. O trabalho alterou 17 arquivos do frontend Vue 3, TypeScript e Tailwind, com foco na leitura das telas, na consistência dos componentes e na navegação por teclado. As alterações estavam locais ao término do trabalho.

## Referências e processo de revisão

A revisão partiu da Visão Geral implementada, das demais telas e componentes da branch, dos protótipos visuais fornecidos e da documentação do framework. A Visão Geral serviu de referência para os fundos em tons quentes, a cor vinho, os cartões e o menu lateral. O objetivo era facilitar tarefas como localizar uma solicitação, comparar resultados na fila e abrir seu acompanhamento.

 A revisão seguiu as orientações de refinamento e verificação visual do plugin a partir da leitura direta dos arquivos do projeto. A primeira rodada no navegador revelou uma falha no fechamento do menu móvel com Escape e baixo contraste no ícone do item ativo. O teste da janela modal também revelou que Tab no último controle podia levar o foco para fora do ciclo esperado. Os três ajustes foram aplicados durante a revisão.

## Estilos, leitura e responsividade

Em `frontend/src/index.css`, foram centralizados valores para superfícies, bordas, textos secundários, títulos e foco. Isso permite que cartões e páginas compartilhem a mesma cor de fundo e de borda, em vez de repetir valores próximos em cada tela. Os painéis adotaram bordas visíveis e cantos de 16 px, com redução de sombras decorativas. A fonte Nunito foi mantida, e títulos de página receberam uma escala adaptável. Vários rótulos, cabeçalhos e textos de apoio antes em 11 px passaram para 12 px.

As tabelas usam números de largura uniforme, o que facilita comparar datas e valores. A tabela reutilizável recebeu cabeçalhos com escopo de coluna, realce de linha ao passar o mouse ou navegar pelos controles e uma mensagem de ausência de resultados. As filas mantêm a rolagem horizontal na própria tabela. Nas telas estreitas, campos de filtro ganham altura e os cartões compartilhados usam espaçamento interno menor.

O foco por teclado recebeu contorno visível. O menu lateral usa um contorno claro sobre o fundo vinho. A interface também respeita a preferência do sistema por movimento reduzido, encurtando animações e transições.

## Navegação, autenticação e estados da interface

- **Menu lateral.** Foi adicionado o link “Ir para o conteúdo”. O controle de recolher o menu passou a ser um botão com estado de expansão. Em telas estreitas, o menu fechado sai da navegação por teclado. Ao abrir, o foco é levado ao menu. Escape fecha o menu e devolve o foco ao botão de abertura.
- **Rota ativa.** O menu indica a página atual visualmente e com `aria-current`. O item Fila de Marcação permanece destacado ao abrir os detalhes de uma solicitação. Os links continuam sendo exibidos conforme as permissões já existentes.
- **Menu de perfil.** Os textos secundários ganharam contraste. Escape fecha o menu de perfil e devolve o foco ao seu botão.
- **Login.** Os campos passaram a usar o estilo compartilhado, têm preenchimento obrigatório e incluem indicações de preenchimento automático para usuário e senha. O botão de visibilidade anuncia “Mostrar senha” ou “Ocultar senha” e informa seu estado. Durante o envio, o botão exibe carregamento e a ação de limpar fica indisponível. A mensagem genérica de erro passou para português.
- **Carregamento e ausência de resultados.** O indicador compartilhado apresenta um status com texto disponível a leitores de tela. A mensagem da tabela reutilizável orienta a ajustar os filtros ou tentar outra busca.
- **Janelas modais.** O componente passou a usar o elemento nativo `<dialog>`, associado ao seu título. Tab e Shift+Tab percorrem os controles internos. A janela pode ser fechada por botão, Escape ou clique no fundo. O teste confirmou o retorno do foco ao botão de origem após fechar.

O refactor ficou na apresentação. As regras clínicas, as permissões, as rotas e o processamento dos dados continuam definidos pelos mecanismos existentes. Os avisos de demonstração foram mantidos nas telas que os exibiam.

## Arquivos alterados

Os caminhos abaixo são relativos à pasta `FrameWorkTemplate/Framework-SETISD-HC-UFPE/frontend/src`.

| Arquivo | Alteração |
|---|---|
| `index.css` | Cores e estilos compartilhados, escala de títulos, foco, ajustes para telas estreitas, rolagem das tabelas e movimento reduzido. |
| `layouts/DefaultLayout.vue` | Atalho para o conteúdo, controles do menu, foco no menu móvel, sinalização da rota ativa e cabeçalho com superfície opaca. |
| `components/Button.vue` | Altura mínima de 44 px, espaçamento entre ícone e texto, contraste das variantes e feedback de carregamento com `aria-busy`. |
| `components/Card.vue` | Superfície, borda e espaçamento comuns para cabeçalho, conteúdo e rodapé. |
| `components/DataTable.vue` | Tabela com região rolável acessível pelo teclado, cabeçalhos semânticos e orientação quando a consulta não retorna dados. |
| `components/LoadingIndicator.vue` | Anúncio de carregamento para tecnologias assistivas. |
| `components/Modal.vue` | Diálogo nativo, título acessível, fechamento por Escape e ciclo de foco. |
| `components/ProfileDropdown.vue` | Contraste dos rótulos e retorno do foco ao fechar com Escape. |
| `components/visao-geral/KpiCard.vue` | Aplicação da superfície compartilhada aos cartões dos indicadores. |
| `views/VisaoGeral.vue` | Título principal em `h1`, remoção do rótulo repetido acima do título e contraste do rodapé demonstrativo. |
| `views/FilaMarcacao.vue` | Indicadores, rótulos dos filtros, cabeçalhos, situações e ações de linha mais legíveis. Região da tabela com nome acessível. |
| `views/FilaEspera.vue` | Padronização dos cartões, contraste dos textos auxiliares e ampliação da área de interação das ações. |
| `views/DetalhesSolicitacao.vue` | Padronização dos painéis e revisão da tipografia e do contraste de textos secundários. |
| `views/Historico.vue` | Revisão de painéis, ações e textos auxiliares do histórico. |
| `views/EntradasSolicitacoes.vue` | Alinhamento visual dos painéis e textos de apoio da importação. |
| `views/Administracao.vue` | Ajuste de superfície, legenda e contraste na implementação dessa tela. |
| `views/Login.vue` | Revisão visual do formulário, preenchimento automático, visibilidade da senha, estados de envio e texto genérico de erro. |

## Verificação e reprodução

| Verificação | Resultado |
|---|---|
| `npm.cmd run build` | Verificação TypeScript e compilação de produção concluídas. |
| `npm.cmd test` | Os 102 testes da suíte do frontend passaram. |
| `python -X utf8 audit_framework.py .` | O auditor aprovou 11 dos 11 critérios do framework. |
| Revisão no navegador | Visão Geral, Fila de Marcação, Fila de Espera, Histórico, Relatórios, Entradas e Coordenação passaram pela verificação de largura em 390, 768 e 1440 px. |
| Interações no navegador | Foram testados o login demonstrativo, a visibilidade da senha, o menu móvel com Escape, a busca sem resultados, a limpeza dos filtros, o avanço e retorno na paginação, a abertura de detalhes e o foco da janela modal. |
| `git diff --check` | O diff final passou na verificação de espaços em branco. |

Para reproduzir a prévia, execute no PowerShell, na pasta `frontend`:

```powershell
$env:VITE_SIGEX_DEMO = '1'
npm.cmd run dev
```

Abra o endereço indicado pelo terminal e entre com a conta demonstrativa da coordenação. Na Fila de Marcação, teste a paginação, faça uma busca sem resultados, limpe os filtros e abra uma solicitação. Em uma janela de cerca de 390 px, abra o menu e pressione Escape. Na galeria `/componentes`, use “Abrir Modal” e confira o ciclo de Tab e o retorno do foco ao fechar.

A validação no navegador usou sessão e dados demonstrativos. O login institucional e as integrações com serviços reais ficaram fora dessa verificação.
