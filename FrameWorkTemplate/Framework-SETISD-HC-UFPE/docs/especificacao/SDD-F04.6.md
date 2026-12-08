# SIGEx-HC · F04.6 · Configuração de prioridade

Base homologada: `7cec09d`. Fontes: seção F04.6 do roadmap, [SDD geral](SDD-F04.md), [contrato SETISD](SPEC.md) e a fila operacional vigente.

## Auditoria e decisões demonstrativas

- A fila de marcação parte da ordem de entrada da store e mantém os filtros F01. A fila de espera tinha notas estáticas de 0 a 100, exibidas na tabela e no detalhe e exportadas no CSV. A ordenação temporal da espera fica como consulta opcional. A ordenação operacional padrão das duas filas usa a função de prioridade.
- O CSV AGHU mantém protocolos e itens separados, mas não fornece evidências confiáveis para os três critérios. O texto de clínica, unidade, código de profissional, localidade ou SID exibido em um fixture não vira pontuação automaticamente. Os critérios recebem valores explicitamente normalizados de 0 a 100, com origem e regra, exclusivamente sintéticos neste incremento.
- A função ponderada usa pesos percentuais inteiros em [0,100] somando exatamente 100. A versão inicial de demonstração usa 34/33/33. Ausência é `null` ou critério inexistente. Peso zero desconsidera o critério; zero informado com peso positivo é conhecido. Se faltar um critério necessário, a nota do item é nula e as contribuições conhecidas continuam visíveis.
- Os valores finitos seguem a representação decimal canônica do número recebido. A soma ponderada usa inteiros em escala decimal e converte o resultado uma vez para `Number`, evitando que erros de associação binária desfaçam empates matemáticos. A ordenação usa esse resultado antes da formatação; a interface mostra até duas casas e preserva as marcas 0/20/40/60/80/100. Dias corridos servem apenas à consulta e à ordenação temporal opcional.
- São elegíveis itens abertos em **Pendente**, **Em análise** ou **Aguardando vaga**, sem informação operacional pendente de conferência e sem resultado congelado. Dados insuficientes para prioridade geram conferência da pontuação, sem fabricar nota. Itens concluídos ou congelados conservam seus resultados anteriores. A publicação não modifica os registros da fila.
- Protocolos são ordenados pela maior pontuação completa de seus itens. Itens incompletos continuam identificados mesmo em grupo com uma nota completa. Sem nota completa, o protocolo fica no grupo de conferência. Empates seguem a ordem de entrada e o ID. A simulação e a ordenação operacional usam o mesmo algoritmo. Normalizações, elegibilidade, agregação e desempate são propostas demonstrativas, pendentes de homologação institucional.

## Comandos e escopo

- A rota `/coordenacao/prioridade` e os comandos de configuração exigem `prioridade.configurar`. A leitura da fila permanece sob a política operacional existente. Na variante institucional, sessão autenticada vê o aviso de indisponibilidade.
- Simular aplica os mesmos dados aos pesos vigentes e aos propostos. A interface recebe valores sintéticos, mostra contribuições, notas e posições na fila e mantém a proposta separada da operação.
- Publicar exige setor, confirmação explícita, revisão-base, pesos válidos e motivo. Registra versão única vigente, autora, data UTC, regra, motivo, revisão e resultados elegíveis antes e depois. Versões anteriores ficam somente leitura. O cálculo projetado pela fila usa a nova versão, sem reescrever protocolos, itens, autoria, estados ou registros históricos.
- Versões e eventos vivem na mesma SPA. Recarregar, fechar ou abrir outra aba reinicia o estado. Sessões simultâneas não compartilham publicações. Autorização no servidor, configuração institucional, persistência, concorrência transacional e auditoria durável permanecem na F07.

## Registro da execução

| Etapa | Evidência |
| --- | --- |
| SDD | Auditoria do indicador estático, ordenação e filtros das duas filas, importação AGHU, autorização e contratos de dados registrados. |
| RED | O domínio falhou inicialmente pela ausência dos módulos. O Chromium no checkpoint da F04.5 falhou pela ausência do link Configuração de prioridade. |
| GREEN | Fórmula tipada, simulação sem mutação, publicação versionada por setor e recálculo das filas elegíveis. Os indicadores, o detalhe e a exportação da espera passaram a compartilhar o resultado calculado. |
| REFACTOR | A ordem operacional e a comparação usam a mesma avaliação; o histórico armazena revisões e resultados antes/depois. A escala visual fica em componente compartilhado. |
| Revisão e correções | Request Changes por desempate decimal incorreto e indicação de comparação sem evidências. Dois testes reproduziram os casos. A soma passou a usar escala decimal antes da conversão para Number; a comparação identifica insuficiência e conferência. Revisão repetida **Approve**, com 12/12 testes dirigidos. |
| Validação automatizada | Frontend 96/96, Chromium 46/46 com R1/R2/R3, backend 9/9 com seis avisos de depreciação. Typecheck, builds Docker das duas variantes, Compose, health checks, varredura dos ativos institucionais, `git diff --check` e auditor SETISD 11/11 passaram. Os ambientes anteriores verificados continuaram saudáveis. |
| Validação visual | Simulação, histórico e fila após publicação em 1280 e 390 px. O Chromium verificou a largura da tela da configuração e o mesmo fluxo funcional nos dois tamanhos. |
| Homologação | F04.6 aguarda aprovação manual. Sem commit. |

## Roteiro de homologação

1. Abra a [demonstração F04.6](http://127.0.0.10:18103/login). Entre como `coordenadora` / `coord123` e abra **Coordenação → Configuração de prioridade**. A versão 1 usa 34% SID, 33% localização e 33% especialidade.
2. Proponha **100% SID, 0% localização, 0% especialidade**. Use os valores sintéticos **100, 0, 0**. Clique em **Simular configuração**. O exemplo passa de 34 para 100 pontos. Na marcação, `000134` sobe da posição 2 para a 1 e `000135` passa da posição 1 para a 3. A fila operacional ainda usa a versão 1 nesse momento.
3. Apague um valor de peso positivo e simule para conferir a ausência. Use `0` como dado conhecido e compare. Volte aos valores do passo anterior para homologar a publicação.
4. Clique em **Revisar publicação**, informe um motivo sintético, marque a confirmação e publique. Em **Histórico de configurações**, confira a versão 2 e a preservação da versão 1 junto de autora, data e motivo.
5. Saia pelo aplicativo e, na mesma aba, entre como `marcadora01` / `marcadora123`. Abra **Fila de Marcação**. O protocolo `000134` aparece primeiro com 100/100 e `000135` passa a 0/100. Em um registro sem evidências, confira a indicação de conferência e os critérios faltantes no detalhe.
6. Tente abrir diretamente `/coordenacao/prioridade` como marcadora ou SETISD demonstrativo. Confira acesso negado. No [institucional mock](http://127.0.0.11:18104/login), entre como `admin` / `admin` e abra a mesma rota para conferir o aviso de indisponibilidade.

## Revisão integrada da F04

A jornada Chromium **F04 integrada** passou na mesma aba, com troca de identidade pelo aplicativo e verificação da autoria operacional após redistribuição e recálculo.

| Incremento | Contrato verificado na jornada integrada |
| --- | --- |
| F04.1 | Login individual, capacidade por perfil e setor e bloqueio de rotas da coordenação para Marcadora e SETISD. Os controles R1 e R2 e a mitigação de R3 seguem na regressão Chromium. |
| F04.2 e F04.3 | Confirmação pública, bloqueio inicial, decisão setorial, concessão exclusiva de vinculação como Marcadora, recusa sem acesso e trilha. |
| F04.4 | Desativação bloqueia o retorno, reativação exige novo login, redistribuição explícita de `000134` mantém a autoria anterior e conserva o protocolo. Atribuições legadas sem vínculo verificável continuam fora do comando. |
| F04.5 | Publicação sintética de mensagem versionada e cópia integral na F03 pela marcadora autorizada. Validação clínica oficial e fontes institucionais seguem pendentes. |
| F04.6 | Simulação isolada, publicação setorial, nova pontuação e ordem na fila da marcadora, sem mudança da responsável redistribuída ou reescrita do histórico. |

As seis entregas reutilizam a sessão demonstrativa individual e a política centralizada. A demonstração não compartilha mutações entre abas ou sessões simultâneas. Persistência, concorrência, revogação e autorização no servidor, fontes e normalizações institucionais, auditoria durável, redistribuição transacional e processamento definitivo seguem pendentes na F07. Mantidos os [15 alertas preexistentes de dependências](AUDITORIA-DEPENDENCIAS-F04.1.md), sem alterações nos manifests e no lockfile.
