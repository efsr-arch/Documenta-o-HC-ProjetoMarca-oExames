# SIGEx-HC — Fontes e dicionário de dados

O SIGEx-HC mantém o estado operacional local de cada item de exame. O AGHU é a fonte institucional dos identificadores de solicitação e exame e continua sendo o sistema em que a marcadora efetiva a marcação. A coordenação administra o catálogo, as vagas conhecidas, as regras e os preparos aprovados. A marcadora registra conferências, contatos e resultados operacionais.

## Exportação AGHU

A exportação é CSV UTF-8, com BOM opcional. O adaptador reconhece vírgula e ponto e vírgula. Os cabeçalhos originais podem estar em qualquer ordem e devem estar presentes uma vez cada. O cabeçalho `data_solicitao` preserva a grafia de origem. Todas as colunas são obrigatórias no cabeçalho. A tabela indica a obrigatoriedade dos valores de cada linha.

| Coluna original | Campo interno | Tipo e obrigatoriedade | Normalização e tratamento de ausência | Uso |
| --- | --- | --- | --- | --- |
| `prontuario` | `Item.prontuario` | Texto opcional no arquivo | Remove espaços externos e preserva zeros à esquerda. Ausência gera conferência. Valores preenchidos passam pela validação de identificador. | Busca, conferência da identidade e conflitos de agenda do paciente. |
| `nome` | `Item.patient_name` | Texto obrigatório | Remove espaços externos e normaliza Unicode NFC. Ausência ou texto inválido rejeita a linha. | Identificação visual autorizada e conferência humana. |
| `telefone` | Sem campo operacional | Coluna da fonte com constante demonstrativa | Ignorada pelo adaptador AGHU, inclusive quando preenchida. | Nenhum uso operacional. |
| `cidade` | Sem campo operacional | Coluna da fonte com constante demonstrativa | Ignorada pelo adaptador AGHU, inclusive quando preenchida. | Nenhum uso em localização ou em prioridade. |
| `estado` | Sem campo operacional | Coluna da fonte com constante demonstrativa | Ignorada pelo adaptador AGHU, inclusive quando preenchida. | Nenhum uso em localização ou em prioridade. |
| `codigo_solicitacao` | `Item.request_code` | Texto obrigatório | Remove espaços externos, preserva zeros à esquerda e valida como identificador. Ausência rejeita a linha. | Agrupa exames de uma solicitação junto com o prontuário conferido. |
| `data_solicitao` | `Item.requested_at` | Data e hora obrigatórias | Aceita data e hora ISO com fração de segundos. Uma hora sem offset é interpretada em America/Recife. Persiste UTC e rejeita data inválida ou ausente. | Data original da solicitação, dias corridos, filtros e tempos de espera. |
| `unidade_solicitante` | `Item.unit` | Texto opcional | Remove espaços externos e normaliza Unicode NFC. Ausência permanece desconhecida. | Filtro e relatório por unidade solicitante. |
| `codigo_exame` | `Item.exam_code` | Texto obrigatório | Remove espaços externos, preserva zeros à esquerda e valida como identificador. Ausência rejeita a linha. | Vincula catálogo, vaga, regras e preparo do exame. |
| `nome_exame` | `Item.exam_name` | Texto obrigatório | Remove espaços externos e normaliza Unicode NFC. Ausência rejeita a linha. | Exibição e busca. O vínculo com o catálogo usa o código. |
| `id_funcionario` | `Item.professional_id` | Texto opcional | Remove espaços externos, preserva zeros à esquerda e valida como identificador. Ausência fica desconhecida. O SQL seleciona o código de pessoa física do AGHU. | Identificação do solicitante no contexto da exportação. |
| `nome_funcionario` | `Item.professional_name` | Texto opcional | Remove espaços externos e normaliza Unicode NFC. Ausência fica desconhecida. | Exibição e filtro combinado na fila. |

Identificadores aceitos têm entre 1 e 64 caracteres, começam com letra ASCII ou dígito e admitem ponto, hífen, sublinhado e barra após o primeiro caractere. Os demais campos importados têm até 250 caracteres e nenhuma ocorrência de caractere de controle. O adaptador rejeita a linha com quantidade incorreta de colunas ou com dado obrigatório inválido. A prévia explica a rejeição pela linha e campo, preservando o conteúdo rejeitado apenas no arquivo de origem.

A análise estrutural local confirmou 576 linhas, 493 códigos de solicitação, 58 solicitações presentes em mais de uma linha e 14 linhas sem prontuário. São 556 pares distintos de solicitação e exame. Há 18 pares com várias linhas e 20 ocorrências excedentes integralmente iguais. A igualdade das linhas da exportação, por si só, não esclarece os itens do AGHU. A validação institucional pode investigar a chave do item e as cardinalidades das junções em uma sessão autorizada de leitura. Esta entrega usa apenas o contrato exportado.

SID, idade, especialidade, localização confiável, capacidade, duração e preparo permanecem desconhecidos até conferência ou cadastro pelas pessoas autorizadas. A unidade solicitante e o nome do profissional não comprovam especialidade.

## Captação e complementação manual

A documentação do processo comprova a captação por formulário e planilha. Há referências tanto a Google Forms quanto a Microsoft Forms. O código disponibiliza mapeamento explícito de colunas até que o Hospital confirme o fornecedor e os cabeçalhos efetivos. Em Entradas, selecione **Planilha de captação** e informe cada cabeçalho na forma em que aparece no CSV. O contrato da API recebe um objeto JSON com os campos internos `request_code`, `patient_name`, `exam_code`, `exam_name` e `requested_at`. Os campos `prontuario`, `unit`, `professional_id`, `professional_name`, `phone`, `city` e `state` são opcionais. Datas e horas no formato brasileiro também são aceitas para captação.

As entradas de captação e manuais seguem para conferência, mesmo quando a estrutura é válida. O telefone informado na captação, quando válido, fica na evidência local como telefone declarado. Cidade e estado declarados ficam na mesma evidência. Uma informação declarada só deve embasar decisões após conferência institucional. A origem do prontuário declarado pode ser consultada pela operação autorizada no histórico de origem do item.

| Campo de origem ou operação | Campo interno | Tipo | Regra |
| --- | --- | --- | --- |
| `phone` mapeado na captação | `phone_declared` na evidência da linha | Texto opcional | Remove separadores usuais e aceita 10 a 13 dígitos. Formato inválido gera conferência. Ausência permanece desconhecida. |
| `city` e `state` mapeados na captação | `city_declared`, `state_declared` | Texto opcional | Normalização de texto. Valores declarados não participam da pontuação. |
| Prontuário de captação ou entrada manual | `prontuario_declared` | Texto opcional | Evidência de origem consultável, preservada separadamente quando a operação corrige o item. |
| Fonte escolhida | `Item.source`, `IntakeBatch.source` | Categoria | `aghu`, `captacao` ou `manual`. Origem e histórico permanecem vinculados à entrada. |
| Controle de importação | `Item.imported_at`, `IntakeBatch.created_at` | Data e hora UTC | Atribuídas na confirmação da entrada. Expressam ingresso no SIGEx-HC. |
| Resultado de processamento | `IntakeLine.result`, `issues`, `candidates` | Categoria e listas | Linha válida, em conferência, rejeitada ou repetida. Candidatos são referências internas para verificação humana. |
| Conferência pela marcadora | `Item.status`, `Item.version` | Categoria e inteiro | Mudança de estado explícita, auditada e sujeita à revisão concorrente. |
| Cadastro administrativo | Catálogo, versão de preparo e configurações do SIGEx-HC | Registros versionados conforme o módulo | Responsabilidade da coordenação, vinculados às fontes de validação aplicáveis. |

## Identidade, repetição e precedência

A identidade de um item é interna. Cada ocorrência do CSV usa uma impressão dos campos normalizados da fonte e um ordinal dentro das ocorrências idênticas. Isso mantém itens potencialmente legítimos, inclusive os indistinguíveis no arquivo. A repetição do mesmo lote retorna o lote original. Uma exportação diferente conserva a multiplicidade já conhecida. Uma nova ocorrência ambígua é registrada em conferência com vínculos para os possíveis correspondentes. O código de solicitação ou o par solicitação/exame, isoladamente, não determina duplicidade.

Em caso de divergência, use os identificadores conferidos no AGHU para resolver a identidade. A captação registra a informação declarada. Dados confirmados manualmente permanecem vinculados ao ato de conferência. O cadastro administrativo define critérios, vagas e instruções aprovadas. A identificação da fonte não autoriza uma sobrescrita automática. A ordem e a versão da configuração de prioridade são responsabilidade da coordenação. O histórico da decisão de importação continua disponível após uma mudança de estado.

O arquivo bruto não é arquivado pelo importador. O limite por lote é 2 MiB e 3.000 linhas de dados. A prévia ocorre sem alterações nas filas. A confirmação reclassifica sob transação, para levar em conta lote concorrente, e registra lote, linhas, itens e auditoria juntos. Para entrada complementar manual, repetir o mesmo identificador da operação por usuária retorna o item anterior. Usar o mesmo identificador com conteúdo diferente gera conflito.

## Consulta de referência e homologação

A consulta fornecida relaciona solicitações, itens, exames, unidades, atendimentos, pacientes, servidores e pessoas físicas em estruturas `agh`. O filtro com `A OR B AND C` aplica a janela temporal apenas a `B`. Se a intenção institucional for que a janela cubra as duas condições de unidade, deve usar `(A OR B) AND C`. O SIGEx-HC não impõe a janela de 60 dias na persistência local ou nos relatórios.

O adaptador CSV é utilizável localmente. A validação da chave institucional de item e do mapeamento real da captação depende de estrutura e credenciais autorizadas. O código de integração direta é preparado para leitura. Nenhuma consulta institucional foi executada nesta entrega. O ticket foi usado como referência estrutural para o painel de finalização e para o acesso a instruções aprovadas por item.
