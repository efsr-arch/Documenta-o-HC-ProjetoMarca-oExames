# SIGEx-HC · F04.4 · Gestão da equipe

Base homologada: `74a98ac`. Fontes: seção 5 do roadmap, [SDD geral](SDD-F04.md) e [contrato SETISD](SPEC.md).

- A rota `/coordenacao/equipe` e os comandos exigem `equipe.gerenciar`. A equipe deriva da mesma coleção de vínculos do login e das aprovações. Só aparecem marcadoras do setor. Busca por nome, usuário, e-mail sintético ou identificação, filtro, paginação, totais do setor antes dos filtros e data de aprovação quando disponível.
- Cada vínculo tem ID próprio estável e revisão inicial 1. A desativação/reativação exige motivo, revisão atual, transição compatível, setor igual à sessão e perfil de marcadora verificado no diretório. O evento retém snapshots, autoria, hora UTC e motivo. A reativação exige login novo. A seleção e as operações usam a sessão atual.
- A redistribuição usa exclusivamente atribuições explícitas por ID de vínculo e revisão da fila de marcação. Nesta base, o fixture sintético `000134` já tem Marcadora A como responsável atual e pertence ao setor A. Seu identificador de vínculo será declarado no próprio fixture. Outros rótulos legados ficam para conferência, inclusive os registros rotulados Marcadora B no conjunto do setor A. A fila de espera e itens importados sem atribuição estruturada ficam fora do comando.

### Complemento de equipe da demonstração

Coordenadora A, Marcadora A, Marcadora B e Marcadora inativa pertencem ao setor A. Marcadora C (`marcadora03`) pertence ao setor B e preserva o cenário de isolamento; a credencial anterior `marcadora02` permanece com Marcadora B. Os rótulos preexistentes dos protocolos `000136` e `000137` são exibidos como **Responsável legado não verificado**: não possuem ID de vínculo e não podem ser redistribuídos. Os eventos históricos e relatórios conservam a autoria originalmente registrada.
- A desativação lista atribuições verificáveis e preserva seus estados. A redistribuição individual de atribuição de marcadora inativa exige revisão atual e destino ativo do mesmo setor. Muda somente a atribuição e seu rótulo atual, com evento antes/depois, autora, hora e motivo. O histórico operacional anterior permanece como foi registrado.
- Eventos pertencem ao setor autorizado e horários exibidos usam `America/Recife`. A interface institucional informa indisponibilidade do serviço em rota de equipe para sessão institucional autenticada, sem disponibilizar consultas ou operações de demonstração.
- Dados e sessão são locais à mesma SPA. Recarregar, fechar ou abrir outra aba não compartilha estado. A demonstração não representa sessões simultâneas, revogação no servidor, auditoria durável ou concorrência transacional. Esses contratos, persistência e redistribuição transacional seguem para a F07.

## Registro da execução

| Etapa | Evidência |
| --- | --- |
| SDD | Contratos de equipe, revisão, auditoria e atribuição documentados antes da implementação. O evento operacional preexistente `evt-001` sustenta a atribuição de `000134` a Marcadora A. |
| RED | As suítes de domínio falharam pela ausência dos módulos de equipe e redistribuição. O Chromium no checkpoint F04.3 falhou pela ausência do link Equipe. |
| GREEN | Gestão setorial no registro de vínculos já usado pelo login e pela F04.3. Redistribuição individual com atribuição verificada e destino ativo do mesmo setor. |
| REFACTOR | A decisão de redistribuição projeta somente a responsável atual na fila a partir do próprio evento. O histórico operacional original conserva seus autores. Rótulos legados continuam fora da mutação. |
| Correção e nova revisão | No primeiro build Chromium, a alteração de outro vínculo disparava os observadores de troca de sessão e ocultava a confirmação. A referência do contexto passou a depender do vínculo da identidade autenticada. A segunda revisão deu Approve e confirmou 18 testes direcionados. |
| Isolamento dos ambientes | Um teste Chromium de sessão lembrada reproduziu o compartilhamento de cookie quando a F04.4 usava o mesmo host institucional da F04.3 com outra porta. A demonstração F04.4 passou a usar `127.0.0.6` e a variante institucional `127.0.0.7`, com as instâncias anteriores preservadas. |
| Validação automatizada | Frontend 82/82, Chromium 39/39 com R1, R2, R3 e o isolamento entre checkpoints, backend 9/9 com seis avisos de depreciação. Typecheck, builds Docker, Compose, `git diff --check` e auditor SETISD 11/11 passaram. Health saudável nas duas variantes novas e nas referências anteriores verificadas. A varredura dos ativos institucionais não encontrou as senhas sintéticas verificadas. |
| Validação visual | Equipe, confirmação da desativação e trilha de redistribuição capturadas em 1280 e 390 px. A lista passou na verificação de rolagem horizontal indevida. |
| Homologação | Aguardando aprovação manual. O worktree mantém a F04.4 sem commit. |

## Roteiro de homologação

Use a [demonstração F04.4](http://127.0.0.6:18083/login) durante todo o fluxo. Navegue pelos links e saia pelo aplicativo para manter o mesmo estado em memória.

1. Em **Solicitar acesso**, informe o nome **Profissional Sintética A**, identificação `demo-sem-vinculo`, e-mail `demo-sem-vinculo@hc.example` e setor A. Entre como `coordenadora` / `coord123` e aprove a solicitação em **Coordenação → Solicitações de acesso**.
2. Abra **Coordenação → Equipe**, busque `sem-vinculo` e confira o ingresso. Desative o vínculo informando um motivo sintético. Saia e tente `sem-vinculo` / `senha-demo`, que deve ficar bloqueada.
3. Entre novamente como coordenadora. Use o filtro **Inativas**, reative a candidata com outro motivo e confira as duas decisões em **Histórico do vínculo**. Saia e entre como `sem-vinculo` / `senha-demo`. O perfil deve ser Marcadora do setor A e a rota Equipe deve resultar em acesso negado.
4. Volte à sessão da coordenadora. Em **Equipe**, abra a desativação de **Marcadora A** (`marcadora01`) e confira `000134 · Tomografia · Em análise`. Confirme com motivo. Confira que o protocolo permanece atribuído a ela até decidir a redistribuição.
5. Abra **Redistribuir 000134**, selecione a marcadora aprovada e confirme com motivo. Em **Histórico de redistribuições**, confira responsável anterior, nova responsável, autora, motivo e horário. No detalhe da fila, o protocolo `000134` deve manter exame e situação e mostrar a nova responsável.
6. Em **Histórico**, busque `000134` e confira que o evento **Status → Em análise** continua atribuído à autora **Marcadora A**. Saia e verifique o bloqueio de `marcadora01` / `marcadora123`. A coordenadora pode reativar o vínculo para um novo login, sem alterar a redistribuição.
7. Na [variante institucional com autenticação mock](http://127.0.0.7:18084/login), entre com `admin` / `admin` e visite `/coordenacao/equipe`. O aviso de indisponibilidade deve aparecer. A referência F03 e os ambientes anteriores seguem separados por host e porta.

O [registro de dependências da F04.1](AUDITORIA-DEPENDENCIAS-F04.1.md) preserva os 15 alertas preexistentes. Os manifests e o lockfile não foram alterados.
