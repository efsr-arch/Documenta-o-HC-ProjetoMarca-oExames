# F09 — Relatórios e Visão Geral

Os filtros de entrada usam a data civil da solicitação. Exame seleciona os itens correspondentes. Marcadora seleciona a responsável que consta no registro consultado. Atribuições históricas dependem do histórico da F07.

| Indicador | Como calcular e quando contar | Fonte atual |
| --- | --- | --- |
| Solicitações nas filas | Um protocolo por registro na fila de espera ou de marcação, pela data da solicitação. Um protocolo pode conter vários itens. | Filas autorizadas do setor na sessão |
| Itens por exame | Contagem dos itens do protocolo. Registros anteriores ao CSV possuem um exame por protocolo. | Mesmas filas |
| Solicitações por unidade | Contagem de protocolos por unidade solicitante, com clínica como alternativa para registros antigos. | Mesmas filas |
| Pendências | Contagem por situação atual dos protocolos selecionados pela data de entrada. | Mesmas filas |
| Marcações no AGHU | Uma por registro de agendamento confirmado no AGHU, na data do registro. | Agendamentos persistidos da F05 |
| Previstos | Agendamentos registrados no AGHU com data prevista no intervalo, excluídos os cancelados ou substituídos. | Agendamentos da F05 no estado consultado |
| Realizações e ausências registradas | Contagem por desfecho e data de registro. A data efetiva do procedimento ainda requer uma fonte própria. | Desfechos persistidos da F05 |
| Cancelamentos | Um evento de transição para cancelado por ocorrência, pela data do evento. | Linha do tempo da F05 |
| Comparecimento | Realizações / (realizações + ausências) nos desfechos do período. Denominador zero produz indisponível. | Desfechos da F05 |
| Espera até o agendamento dos realizados | Soma dos dias entre solicitação e data agendada, dividida pelos realizados no recorte com datas válidas em ordem cronológica. | Agendamentos e desfechos da F05 |
| Estoque ao final do período | Saldo de entradas e saídas até o fim do dia. Requer saldo inicial e histórico completo de transições entre filas. | Aguarda F07 |
| Capacidade e ocupação | Vagas ofertadas no período e vagas ocupadas / ofertadas, com capacidade válida na data de cada vaga. | Aguarda histórico integrado da F08 |
| Reaproveitamento | Vagas liberadas e ocupadas novamente, vinculadas pela mesma vaga. | Aguarda histórico integrado da F08 |

A comparação usa o período imediatamente anterior com igual número de dias inclusivos. O CSV e a impressão utilizam o recorte aplicado. Os totais das filas refletem os protocolos ainda presentes na sessão. O histórico completo de solicitações recebidas exige a persistência das entradas, inclusive depois que elas saem das filas. A falta de conexão com a F05 deixa os indicadores de acompanhamento indisponíveis.
