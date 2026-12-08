# SIGEx-HC · F04.5 · Preparos dos exames

Base homologada: `3d7f336`. Fontes: seção 5 do roadmap, [SDD geral](SDD-F04.md), [contrato SETISD](SPEC.md) e F03 em `d6ee42b`.

## Auditoria de entrada

- `data/catalogoPreparos.ts` tem três sementes sintéticas. O resolvedor em `services/preparoExames.ts` é o único leitor operacional. `FilaMarcacao.vue` usa esse resolvedor e `PreparoExame.vue` exibe, copia e oferece cópia manual em caso de falha.
- Solicitações AGHU usam `exames[]` com ID próprio e código por linha. A referência legada local é `codigoPreparoLocal`. Nome serve à busca e exibição. O contexto da solicitação se aplica aos itens sem contexto próprio. Referências em conflito, código desconhecido, origem incorreta ou contexto específico não cadastrado ficam sem mensagem. Nenhuma variante clínica foi presumida.
- O catálogo configurável mantém as sementes F03 no setor A e versões privadas por setor e chave. As definições dos exames são compartilhadas. O código sintético `DEMC3` é cadastrado no catálogo sem preparo inicial para testar ausência e primeiro cadastro.
- A rota `/coordenacao/preparos` e os comandos de gestão exigem `preparo.configurar`. A leitura operacional exige `preparo.copiar` e expõe só a vigente. Na variante institucional, sessão autenticada pode ver o aviso de indisponibilidade.

## Versionamento

- Chave inequívoca por sistema, código e contexto, quando cadastrado. Cada revisão do registro admite uma operação. O rascunho cria número e ID próprios, conteúdo literal, tipo, fonte, motivo, autora e horário UTC. Uma edição legítima cria outra versão e marca a versão de trabalho anterior como substituída. Conteúdo idêntico à versão vigente mais recente ou à versão de trabalho atual não cria duplicata.
- Fluxo demonstrativo explícito: rascunho → aguardando validação → autorizada sinteticamente → vigente. A simulação registra a operadora e fica associada à versão exata. Os comandos de gravação não aceitam alegações de aprovação oficial. Publicar exige autorização da versão e motivo, substitui apenas a vigente da mesma chave e preserva o histórico. Desativar exige confirmação e motivo, deixa o exame sem preparo vigente e não restaura versões anteriores.
- Cada transição guarda autoria, hora UTC, motivo e estados anterior/posterior. A tela usa o fuso America/Recife. Remover ou alterar uma instrução antiga não faz parte do contrato.
- A prévia, o teste de cópia e a F03 usam o formatador comum. Espaços, acentos, recomendações e quebras de linha permanecem literais, com aviso demonstrativo. A declaração sintética de ausência de necessidade é distinta de ausência de cadastro. Nenhum texto é interpretado como HTML ou gerado automaticamente.

## Limites e aceite

Dados e revisões são privados à SPA em memória. Trocas de login na mesma aba preservam o registro. Recarregar, fechar ou abrir outra aba usa um estado independente. Sessões simultâneas não compartilham alterações. A F07 cobre persistência, autorização no servidor, auditoria durável e concorrência transacional. O Hospital ainda precisa homologar o fluxo clínico, fontes, responsáveis e contextos oficiais.

## Complemento · Catálogo dinâmico

O catálogo deixa de depender de uma lista fechada de exames sintéticos. A coordenadora pode cadastrar origem, código, nome e contexto explícito; a chave operacional permanece origem + código + contexto. A busca por nome serve somente para localizar o cadastro. Conflito de código/contexto com outro nome é rejeitado e nenhuma instrução é associada pelo nome.

Exames AGHU aptos passam a integrar a busca somente depois da confirmação do lote. A identificação guarda `AGHU`, código e nome, com contexto ausente explicitamente quando a importação não fornece esse campo. Linhas sem código ou nome e códigos com colisão de nome não são incorporados. A solicitação conserva seus códigos e itens; a F03 resolve o preparo vigente por origem/código/contexto e oferece a cópia pelo mesmo formatador. O catálogo não gera recomendações nem textos clínicos.

| Etapa complementar | Evidência |
| --- | --- |
| SDD | Inclusão manual, incorporação somente após confirmação e preservação da chave exata especificadas acima. |
| RED | O catálogo fechado não listava um código manual ou recém-importado. |
| GREEN | Formulário de cadastro; origem de cadastro exibida; importações confirmadas incorporadas à consulta; publicação e cópia na solicitação correspondente. |
| REFACTOR | Índice dinâmico único por chave, conflito de código/nome rejeitado, metadados reativos à sessão e resolução sem fallback pelo nome. |
| Revisão | Revisão de segunda passagem conferiu autorização da coordenadora, associação setorial por código e contexto e manutenção de texto literal. Nenhuma recomendação clínica é criada. |
| Validação | 98 testes frontend, 48 cenários Chromium e 9 testes backend; typecheck, builds Docker nas duas variantes e auditoria SETISD 11/11. |

## Registro da execução

| Etapa | Evidência |
| --- | --- |
| SDD | Catálogo F03 identificado como semente única. Mapeamento de consumidores, chaves, contexto, permissões e fluxo sintético documentado. |
| RED | Os primeiros casos falharam porque o módulo de catálogo configurável não existia. No Chromium, a F04.4 não oferecia o link Preparos dos exames. |
| GREEN | Consulta por código/nome, edição, prévia, cópia, fluxo de validação sintética, publicação, histórico e desativação. A F03 lê a versão vigente da store, respeitando cada item de exame. |
| REFACTOR | O resolvedor F03 passou a exigir a fonte autorizada, sem fallback estático paralelo. A trilha guarda somente os snapshots das versões alteradas. Prévia, confirmação e cópia usam o formatador compartilhado. |
| Revisão e correções | Request Changes na primeira revisão. Dois cenários reproduziram associação indevida com contexto desconhecido e duplicação após envio à validação. Corrigidos com validação de contexto, rejeição de duplicatas e estado de trabalho substituído. O filtro distingue falta de vigência de falta de cadastro. A nova revisão deu **Approve**, com 12/12 testes direcionados. |
| Validação automatizada | Frontend 88/88, Chromium 42/42 com R1, R2 e isolamento R3, backend 9/9 com seis avisos de depreciação. Typecheck, dois builds Docker, Compose, `git diff --check` e auditor SETISD 11/11 passaram. Health saudável nas variantes novas e nas referências anteriores verificadas. A varredura dos ativos institucionais não encontrou as senhas demonstrativas verificadas. |
| Validação visual | Editor, prévia, histórico e cópia no detalhe da fila conferidos a 1280 e 390 px. As duas larguras passaram na verificação de largura e no fluxo completo de publicação, troca de sessão, cópia literal com aviso e desativação. |
| Homologação | Aguardando aprovação manual. Implementação sem commit. |

## Roteiro de homologação

1. Abra a [demonstração F04.5](http://127.0.0.8:18093/login). Entre como `coordenadora` / `coord123` e abra **Coordenação → Preparos dos exames**. Busque `demo-tomografia` e escolha **Configurar**.
2. Informe uma mensagem de ensaio, por exemplo, «Linha sintética de verificação da cópia», deixe uma linha em branco e acrescente «Segunda linha de ensaio». Use **Teste sintético F04.5** como fonte e **Conferência de formatação** como motivo. Confira **Prévia da mensagem** e **Testar cópia**. Salve o rascunho. A instrução anterior continua vigente na fila.
3. Use **Enviar para validação**, **Aplicar autorização sintética** e **Publicar versão**. Confira o conteúdo exato apresentado nos passos de autorização e publicação e confirme cada operação com motivo sintético.
4. Saia pelo aplicativo e, na mesma aba, entre como `marcadora01` / `marcadora123`. Abra o protocolo `000134` na **Fila de Marcação**, copie o preparo e compare o aviso, o título e o texto integral com a prévia. A rota de configuração fica indisponível à marcadora.
5. Saia, entre como coordenadora e volte ao exame. Em **Histórico de versões**, confira a semente anterior e os eventos da nova versão. Selecione **Desativar preparo** e confirme com motivo. Volte à fila pelo aplicativo e confira que o protocolo ficou sem preparo disponível.
6. Para testar um primeiro cadastro, filtre **Sem preparo vigente** e escolha `DEMC3`, exibido como **Sem preparo cadastrado**. Use somente conteúdo sintético. O tipo **Declaração sintética de ausência de necessidade** permanece distinguível da falta de cadastro após ser autorizado e publicado.
7. Na [variante institucional mock](http://127.0.0.9:18094/login), entre com `admin` / `admin` e abra `/coordenacao/preparos`. A tela informa a indisponibilidade do serviço. Os hosts da F04.5 são distintos dos das homologações anteriores.

Os manifests e o lockfile não foram alterados. O [registro dos 15 alertas de dependências](AUDITORIA-DEPENDENCIAS-F04.1.md) continua aplicável.
