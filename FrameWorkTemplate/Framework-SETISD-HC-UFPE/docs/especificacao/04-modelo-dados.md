# Modelo de Dados e Dicionário

## 1. Modelo Entidade-Relacionamento
```mermaid
erDiagram
    PACIENTE ||--o{ PRONTUARIO : possui
    PACIENTE {
        string nome
        string cpf
        string cns
        date data_nascimento
    }
    PRONTUARIO ||--|{ EVOLUCAO : contem
    PRONTUARIO {
        int id
        datetime data_criacao
    }
    EVOLUCAO {
        string descricao
        string responsavel_crm
    }
    AUDIT_LOG {
        int id
        datetime created_at
        string usuario
        string categoria
        string acao
        string recurso
        json dados_anteriores
        json dados_novos
        string ip_origem
    }
```

## 2. Dicionário de Dados
* Tabelas: `PACIENTES`, `PRONTUARIOS`, `REFRESH_TOKENS`, `AUDIT_LOGS`.

### [SCHEMA] Esquema JSON - AuditLog
```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "AuditLog",
  "type": "object",
  "properties": {
    "usuario": { "type": "string" },
    "categoria": { "type": "string", "enum": ["SEGURANCA", "NEGOCIO_CLINICO", "CONFIGURACAO"] },
    "acao": { "type": "string" },
    "recurso": { "type": "string" },
    "dados_anteriores": { "type": ["object", "null"] },
    "dados_novos": { "type": ["object", "null"] },
    "ip_origem": { "type": ["string", "null"] }
  },
  "required": ["usuario", "categoria", "acao", "recurso"]
}
```

### [SCHEMA] Esquema JSON - Paciente
```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "Paciente",
  "type": "object",
  "properties": {
    "nome": { "type": "string", "minLength": 3 },
    "cpf": { "type": "string", "pattern": "^[0-9]{11}$" },
    "cns": { "type": "string", "pattern": "^[0-9]{15}$" },
    "data_nascimento": { "type": "string", "format": "date" }
  },
  "required": ["nome", "cpf", "data_nascimento"]
}
```

## 3. Regras de Integridade
* Trilha de auditoria obrigatória em `audit_logs` para mutações e proibição de exclusão física de registros de auditoria.

## 4. Modelo relacional da F07.1 (fundação)

Aplicado por migrations Alembic (`a7c3e91b2d10`, sobre `f5a1c9d2e4b0`), na inicialização do aplicativo ou por `alembic upgrade head`. O esquema não é mais criado por `create_all`. A reaplicação é idempotente e `audit_logs` nunca é recriada nem removida. `downgrade` remove apenas as tabelas da F07.1.

```mermaid
erDiagram
    SETORES ||--o{ VINCULOS : "setor_id"
    IDENTIDADES ||--o| VINCULOS : "1 vínculo por identidade"
    SETORES ||--o{ PEDIDOS_ACESSO : recebe
    PEDIDOS_ACESSO ||--o{ EVENTOS_ACESSO : registra
    VINCULOS ||--o{ EVENTOS_EQUIPE : registra
    SETORES ||--o{ LOTES_IMPORTACAO : recebe
    SETORES ||--o{ SOLICITACOES : isola
    LOTES_IMPORTACAO ||--o{ SOLICITACOES : origina
    VINCULOS ||--o{ SOLICITACOES : "responsável"
    SOLICITACOES ||--|{ ITENS_SOLICITACAO : contém
    SOLICITACOES ||--o{ PENDENCIAS_SOLICITACAO : possui
    SOLICITACOES ||--o{ MOVIMENTACOES_FILA : histórico
    PREPAROS_CATALOGO ||--o{ PREPAROS_VERSAO : versiona
    SETORES ||--o{ PREPAROS_VERSAO : "por setor"
    SETORES ||--o{ PRIORIDADE_VERSOES : "pesos por setor"
    SETORES ||--o{ EVENTOS_CONFIGURACAO : audita
```

| Incremento | Tabelas |
| --- | --- |
| F07.2 Identidade e acesso | `setores`, `identidades`, `vinculos`, `pedidos_acesso`, `eventos_acesso`, `eventos_equipe` |
| F07.3 Entrada e filas | `lotes_importacao`, `solicitacoes`, `itens_solicitacao`, `pendencias_solicitacao`, `movimentacoes_fila` |
| F07.4 Configurações | `preparos_catalogo`, `preparos_versao`, `prioridade_versoes`, `eventos_configuracao` |
| F07.5 Operação | Tabelas da F05 (`acompanhamentos_exame` etc.) mantidas. A ligação com `itens_solicitacao` entra na F07.5 |

**Regras garantidas pelo banco**
* Chaves estrangeiras ativas (`PRAGMA foreign_keys=ON`), `ON DELETE RESTRICT` nas trilhas e `CASCADE` apenas em itens e pendências.
* `vinculos`: uma identidade por vínculo. Administrador sem setor, demais perfis com setor.
* `pedidos_acesso`: `email` e `identificacao_funcional` únicos. Decisão exige autoria e horário. Recusa exige motivo.
* `solicitacoes`: `(setor_id, protocolo)` único. `codigo_externo` único por setor somente quando existe, sem inventar chave. Responsável é um vínculo ou um rótulo legado, nunca ambos.
* `lotes_importacao`: `(setor_id, hash_conteudo)` único para idempotência da importação.
* `preparos_versao` e `prioridade_versoes`: no máximo uma versão vigente (índice parcial). Pesos de 0 a 100 somando 100.
* Concorrência: coluna `revisao` com `atualizar_por_revisao()` (otimista) e `DatabaseManager.unit_of_work()`, que usa `BEGIN IMMEDIATE` no SQLite e desfaz tudo em caso de erro.

**Dados sintéticos:** `python -m src.seeds.demo` (ou `SEED_DEMO=1`) aplica um conjunto fixo e idempotente, equivalente às fixtures do frontend. É recusado com `ENV=production`.
