# Modelagem e Arquitetura do Banco de Dados — KMKC Notas

## 1. Análise de Requisitos e Regras de Negócio

O sistema **KMKC Notas** é um portal corporativo da **KMKC Transportes & Turismo** (unidade **Matriz**) dedicado ao recebimento, extração de metadados, controle de ciclo de vida e exportação contábil de **Notas Fiscais (NF-e e NFS-e)** em **PDF (DANFE/Espelho)** e **XML**.

### Regras de Negócio Consolidadas
1. **Unidade Organizacional**: Operação centralizada na **Matriz — KMKC Transportes**, modelada na entidade `company_units` para garantir integridade e permitir futura expansão multi-filial sem quebra de esquema.
2. **Perfis e Permissões (RBAC + Sobrescrita)**:
   - Dois perfis base: **Administrador** (`admin`) e **Usuário** (`user`).
   - Permissões granulares: envio/registro de notas (`invoices:upload`), alteração de status (`invoices:update_status`), cancelamento (`invoices:cancel`), exportação de lotes (`reports:export`) e gerenciamento de usuários (`users:manage`).
   - O perfil concede um conjunto padrão (`role_permissions`), podendo haver concessão ou revogação explícita por usuário (`user_permissions`).
3. **Normalização de Emitentes e Destinatários**:
   - Emitentes e destinatários são normalizados em `fiscal_parties` indexados por documento único (`CNPJ` ou `CPF`), evitando inconsistência de razão social entre notas fiscais.
4. **Notas Fiscais e Arquivos**:
   - Modelos suportados: `NFE` e `NFSE`.
   - Tipos de operação: `INBOUND` (Entrada) e `OUTBOUND` (Saída).
   - Ciclo de status: **`PAID`** (Pago), **`PENDING`** (Pendente) e **`CANCELLED`** (Cancelada).
   - Uma mesma nota fiscal pode possuir até um arquivo **`PDF`** e até um arquivo **`XML`** vigentes (`invoice_files`), com limite máximo de **10 MB** por arquivo (`10485760` bytes), hash SHA-256 para integridade e payload JSONB opcional com os metadados extraídos automaticamente.
5. **Auditoria, Soft Delete e Rastreabilidade**:
   - Mudanças de status geram registros imutáveis em `invoice_status_history`.
   - Usuários e notas fiscais utilizam `deleted_at` (exclusão lógica) para preservar integralmente o histórico fiscal e a rastreabilidade de quem registrou ou alterou cada documento.
   - Tokens de sessão (`refresh_tokens`) e recuperação de senha (`password_reset_tokens`) armazenam exclusivamente hashes SHA-256 (nunca o token em texto plano).

---

## 2. Diagrama Entidade-Relacionamento (ER)

```mermaid
erDiagram
    COMPANY_UNITS ||--o{ USERS : "vincula"
    DEPARTMENTS ||--o{ USERS : "agrupa"
    ROLES ||--o{ USERS : "classifica"
    ROLES ||--o{ ROLE_PERMISSIONS : "possui"
    PERMISSIONS ||--o{ ROLE_PERMISSIONS : "compoe"
    USERS ||--o{ USER_PERMISSIONS : "sobrescreve"
    PERMISSIONS ||--o{ USER_PERMISSIONS : "atribuida"
    USERS ||--o{ REFRESH_TOKENS : "autentica"
    USERS ||--o{ PASSWORD_RESET_TOKENS : "solicita"

    COMPANY_UNITS ||--o{ INVOICES : "recebe_ou_emite"
    USERS ||--o{ INVOICES : "envia"
    FISCAL_PARTIES ||--o{ INVOICES : "emite"
    FISCAL_PARTIES ||--o{ INVOICES : "destina"

    INVOICES ||--o{ INVOICE_FILES : "anexa"
    USERS ||--o{ INVOICE_FILES : "faz_upload"
    INVOICES ||--o{ INVOICE_STATUS_HISTORY : "registra_historico"
    USERS ||--o{ INVOICE_STATUS_HISTORY : "altera_status"

    COMPANY_UNITS ||--o{ FISCAL_REPORTS : "consolida"
    USERS ||--o{ FISCAL_REPORTS : "gera"
    USERS ||--o{ NOTIFICATIONS : "recebe"
    INVOICES ||--o{ NOTIFICATIONS : "origina"

    COMPANY_UNITS {
        uuid id PK
        varchar code UK
        varchar legal_name
        varchar trade_name
        char cnpj UK
        boolean is_headquarters
        boolean is_active
        timestamptz created_at
        timestamptz updated_at
    }

    DEPARTMENTS {
        uuid id PK
        varchar code UK
        varchar name UK
        boolean is_active
        timestamptz created_at
        timestamptz updated_at
    }

    ROLES {
        uuid id PK
        varchar code UK
        varchar name
        varchar description
        boolean is_system
        timestamptz created_at
        timestamptz updated_at
    }

    PERMISSIONS {
        uuid id PK
        varchar code UK
        varchar name
        varchar description
        timestamptz created_at
    }

    ROLE_PERMISSIONS {
        uuid role_id PK,FK
        uuid permission_id PK,FK
    }

    USERS {
        uuid id PK
        varchar full_name
        varchar email UK
        varchar password_hash
        uuid role_id FK
        uuid department_id FK
        uuid unit_id FK
        boolean is_active
        timestamptz last_login_at
        timestamptz created_at
        timestamptz updated_at
        timestamptz deleted_at
    }

    USER_PERMISSIONS {
        uuid user_id PK,FK
        uuid permission_id PK,FK
        boolean granted
        uuid granted_by FK
        timestamptz created_at
        timestamptz updated_at
    }

    REFRESH_TOKENS {
        uuid id PK
        uuid user_id FK
        char token_hash UK
        boolean remember_me
        timestamptz expires_at
        timestamptz revoked_at
        varchar user_agent
        inet ip_address
        timestamptz created_at
    }

    PASSWORD_RESET_TOKENS {
        uuid id PK
        uuid user_id FK
        char token_hash UK
        timestamptz expires_at
        timestamptz used_at
        timestamptz created_at
    }

    FISCAL_PARTIES {
        uuid id PK
        varchar document_type
        varchar document_number UK
        varchar legal_name
        varchar trade_name
        varchar state_registration
        varchar city
        char state
        timestamptz created_at
        timestamptz updated_at
    }

    INVOICES {
        uuid id PK
        uuid unit_id FK
        uuid uploaded_by FK
        uuid issuer_id FK
        uuid recipient_id FK
        varchar fiscal_model
        varchar operation_type
        varchar status
        varchar invoice_number
        varchar series
        char access_key UK
        varchar verification_code
        timestamptz issue_date
        date competence_month
        varchar operation_nature
        numeric total_amount
        text notes
        timestamptz paid_at
        timestamptz cancelled_at
        varchar cancellation_reason
        timestamptz created_at
        timestamptz updated_at
        timestamptz deleted_at
    }

    INVOICE_FILES {
        uuid id PK
        uuid invoice_id FK
        varchar file_type
        varchar original_filename
        varchar storage_path UK
        varchar mime_type
        integer file_size_bytes
        char sha256_hash
        varchar extraction_status
        jsonb extracted_payload
        uuid uploaded_by FK
        timestamptz created_at
    }

    INVOICE_STATUS_HISTORY {
        uuid id PK
        uuid invoice_id FK
        varchar previous_status
        varchar new_status
        uuid changed_by FK
        varchar reason
        timestamptz created_at
    }

    FISCAL_REPORTS {
        uuid id PK
        uuid unit_id FK
        uuid generated_by FK
        varchar title
        varchar template_type
        varchar export_format
        date competence_month
        jsonb filters_applied
        boolean include_xml
        boolean include_pdf
        boolean include_csv
        integer total_invoices
        numeric total_amount
        varchar storage_path
        integer file_size_bytes
        timestamptz created_at
    }

    NOTIFICATIONS {
        uuid id PK
        uuid user_id FK
        uuid invoice_id FK
        varchar category
        varchar title
        varchar message
        boolean is_read
        timestamptz read_at
        timestamptz created_at
    }
```

---

## 3. Modelos Conceitual, Lógico e Normalização (3FN)

### Verificação até a Terceira Forma Normal (3FN)
- **1FN (Atomicidade)**: Todos os atributos são atômicos. Não há listas concatenadas em texto (ex.: permissões são modeladas em `permissions` + `role_permissions` + `user_permissions`, arquivos em `invoice_files`).
- **2FN (Dependência Funcional Total)**: As únicas tabelas com chave primária composta (`role_permissions` e `user_permissions`) possuem atributos não-chave dependentes integralmente da chave composta (`(user_id, permission_id)` -> `granted`, `granted_by`). Todas as demais entidades possuem chave primária simples (`id UUID`) e restrições `UNIQUE` sobre suas chaves naturais.
- **3FN (Ausência de Dependências Transitivas)**:
  - Dados de perfil e departamento não ficam duplicados em `users` (`role_id` -> `roles`, `department_id` -> `departments`).
  - Dados cadastrais de Emitente e Destinatário (`legal_name`, `document_number`, `city`, `state`) ficam exclusivamente em `fiscal_parties`, referenciados por `issuer_id` e `recipient_id` em `invoices`.
  - Metadados e binários de PDF/XML ficam em `invoice_files`, permitindo até um PDF e um XML por nota sem colunas nulas redundantes na tabela `invoices`.
  - O histórico de transições de status fica em `invoice_status_history` sem misturar múltiplos eventos em uma única coluna.

### Exceções Controladas e Justificativas
- `fiscal_reports.total_invoices` e `fiscal_reports.total_amount`: são **snapshots históricos** do momento da exportação do pacote contábil; não podem ser recalculados dinamicamente depois porque novas notas podem ser importadas ou canceladas na mesma competência após o fechamento.
- `invoice_files.extracted_payload` e `fiscal_reports.filters_applied` (`JSONB`): armazenam respectivamente o retorno bruto do parser XML/PDF e o snapshot dos filtros aplicados no relatório, mantendo todas as colunas consultáveis em campos relacionais tipados.

---

## 4. Dicionário de Dados e Relacionamentos

### 4.1 `company_units`
Armazena a unidade empresarial da KMKC (inicializada com a **Matriz**).
| Coluna | Tipo | Restrições | Descrição |
|---|---|---|---|
| `id` | `UUID` | `PK`, `DEFAULT gen_random_uuid()` | Identificador único |
| `code` | `VARCHAR(30)` | `NOT NULL`, `UNIQUE` | Código da unidade (`MATRIZ`) |
| `legal_name` | `VARCHAR(200)` | `NOT NULL` | Razão social |
| `trade_name` | `VARCHAR(150)` | `NOT NULL` | Nome fantasia |
| `cnpj` | `CHAR(14)` | `NOT NULL`, `UNIQUE`, `CHECK (cnpj ~ '^[0-9]{14}$')` | CNPJ sem pontuação |
| `is_headquarters` | `BOOLEAN` | `NOT NULL`, `DEFAULT TRUE` | Indica se é a matriz |
| `is_active` | `BOOLEAN` | `NOT NULL`, `DEFAULT TRUE` | Unidade ativa |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, `DEFAULT NOW()` | Data de criação |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL`, `DEFAULT NOW()` | Data da última atualização |

### 4.2 `departments`
Departamentos internos da KMKC.
| Coluna | Tipo | Restrições | Descrição |
|---|---|---|---|
| `id` | `UUID` | `PK` | Identificador único |
| `code` | `VARCHAR(30)` | `NOT NULL`, `UNIQUE` | Código normalizado |
| `name` | `VARCHAR(100)` | `NOT NULL`, `UNIQUE` | Nome do departamento |
| `is_active` | `BOOLEAN` | `NOT NULL`, `DEFAULT TRUE` | Status ativo |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, `DEFAULT NOW()` | Criação |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL`, `DEFAULT NOW()` | Atualização |

### 4.3 `roles`, `permissions`, `role_permissions`, `user_permissions`
- `roles`: Perfis `admin` (Administrador) e `user` (Usuário).
- `permissions`: Catálogo de permissões granulares (`invoices:upload`, `invoices:update_status`, `invoices:cancel`, `reports:export`, `users:manage`).
- `role_permissions`: `role_id` (`FK -> roles.id ON DELETE CASCADE ON UPDATE CASCADE`), `permission_id` (`FK -> permissions.id ON DELETE CASCADE ON UPDATE CASCADE`).
- `user_permissions`: `user_id` (`FK -> users.id ON DELETE CASCADE`), `permission_id` (`FK -> permissions.id ON DELETE CASCADE`), `granted BOOLEAN NOT NULL`, `granted_by` (`FK -> users.id ON DELETE SET NULL`).

### 4.4 `users`
| Coluna | Tipo | Restrições | Descrição |
|---|---|---|---|
| `id` | `UUID` | `PK` | Identificador do colaborador |
| `full_name` | `VARCHAR(150)` | `NOT NULL` | Nome completo |
| `email` | `VARCHAR(255)` | `NOT NULL`, `UNIQUE`, `CHECK (email = LOWER(email))` | E-mail corporativo em minúsculas |
| `password_hash` | `VARCHAR(255)` | `NOT NULL` | Hash seguro da senha |
| `role_id` | `UUID` | `NOT NULL`, `FK -> roles.id ON DELETE RESTRICT ON UPDATE CASCADE` | Perfil de acesso |
| `department_id` | `UUID` | `NULL`, `FK -> departments.id ON DELETE SET NULL ON UPDATE CASCADE` | Departamento |
| `unit_id` | `UUID` | `NOT NULL`, `FK -> company_units.id ON DELETE RESTRICT ON UPDATE CASCADE` | Unidade (Matriz) |
| `is_active` | `BOOLEAN` | `NOT NULL`, `DEFAULT TRUE` | Controle de acesso ativo/desativado |
| `last_login_at` | `TIMESTAMPTZ` | `NULL` | Último login bem-sucedido |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, `DEFAULT NOW()` | Criação |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL`, `DEFAULT NOW()` | Atualização |
| `deleted_at` | `TIMESTAMPTZ` | `NULL` | Soft delete |

### 4.5 `refresh_tokens` e `password_reset_tokens`
- `refresh_tokens`: controla sessões ("Manter conectado"), expiração, revogação (`revoked_at`), IP (`INET`) e User-Agent.
- `password_reset_tokens`: armazena hash SHA-256 do token de redefinição, expiração (`expires_at`) e uso único (`used_at`).

### 4.6 `fiscal_parties`
| Coluna | Tipo | Restrições | Descrição |
|---|---|---|---|
| `id` | `UUID` | `PK` | Identificador da empresa/pessoa |
| `document_type` | `VARCHAR(4)` | `NOT NULL`, `CHECK IN ('CNPJ', 'CPF')` | Tipo do documento |
| `document_number` | `VARCHAR(14)` | `NOT NULL`, `UNIQUE` | Somente dígitos (11 para CPF, 14 para CNPJ via CHECK) |
| `legal_name` | `VARCHAR(200)` | `NOT NULL` | Razão social / Nome |
| `trade_name` | `VARCHAR(150)` | `NULL` | Nome fantasia |
| `state_registration` | `VARCHAR(30)` | `NULL` | Inscrição estadual |
| `city` | `VARCHAR(100)` | `NULL` | Município |
| `state` | `CHAR(2)` | `NULL`, `CHECK (state IS NULL OR state ~ '^[A-Z]{2}$')` | UF |
| `created_at` / `updated_at` | `TIMESTAMPTZ` | `NOT NULL`, `DEFAULT NOW()` | Auditoria |

### 4.7 `invoices`
| Coluna | Tipo | Restrições | Descrição |
|---|---|---|---|
| `id` | `UUID` | `PK` | Identificador da nota fiscal |
| `unit_id` | `UUID` | `NOT NULL`, `FK -> company_units.id ON DELETE RESTRICT` | Unidade KMKC (Matriz) |
| `uploaded_by` | `UUID` | `NOT NULL`, `FK -> users.id ON DELETE RESTRICT` | Usuário que registrou a nota |
| `issuer_id` | `UUID` | `NOT NULL`, `FK -> fiscal_parties.id ON DELETE RESTRICT` | Emitente |
| `recipient_id` | `UUID` | `NULL`, `FK -> fiscal_parties.id ON DELETE RESTRICT` | Destinatário |
| `fiscal_model` | `VARCHAR(10)` | `NOT NULL`, `CHECK IN ('NFE', 'NFSE')` | Modelo fiscal |
| `operation_type` | `VARCHAR(10)` | `NOT NULL`, `CHECK IN ('INBOUND', 'OUTBOUND')` | Entrada ou Saída |
| `status` | `VARCHAR(15)` | `NOT NULL`, `DEFAULT 'PENDING'`, `CHECK IN ('PAID', 'PENDING', 'CANCELLED')` | Ciclo: Pago, Pendente, Cancelada |
| `invoice_number` | `VARCHAR(20)` | `NOT NULL` | Número da nota |
| `series` | `VARCHAR(10)` | `NOT NULL`, `DEFAULT '1'` | Série (`1`, `U`, etc.) |
| `access_key` | `CHAR(44)` | `NULL`, `UNIQUE`, `CHECK (access_key IS NULL OR access_key ~ '^[0-9]{44}$')` | Chave de acesso 44 dígitos |
| `verification_code` | `VARCHAR(60)` | `NULL` | Código de verificação (NFS-e) |
| `issue_date` | `TIMESTAMPTZ` | `NOT NULL` | Data/hora de emissão |
| `competence_month` | `DATE` | `NOT NULL`, `CHECK (EXTRACT(DAY FROM competence_month) = 1)` | Mês de competência |
| `operation_nature` | `VARCHAR(200)` | `NULL` | Natureza da operação |
| `total_amount` | `NUMERIC(15, 2)` | `NOT NULL`, `CHECK (total_amount >= 0)` | Valor total em BRL |
| `notes` | `TEXT` | `NULL` | Observações internas |
| `paid_at` | `TIMESTAMPTZ` | `NULL` | Data/hora da baixa como Pago |
| `cancelled_at` | `TIMESTAMPTZ` | `NULL` | Data/hora do cancelamento |
| `cancellation_reason` | `VARCHAR(500)` | `NULL` | Justificativa do cancelamento |
| `created_at` / `updated_at` / `deleted_at` | `TIMESTAMPTZ` | Auditoria e soft delete | Controle temporal |

**Restrições adicionais em `invoices`**:
- `uq_invoices_natural_active`: Índice único parcial em `(issuer_id, fiscal_model, invoice_number, series) WHERE deleted_at IS NULL`.
- `chk_invoices_paid_timestamp`: `(status = 'PAID' AND paid_at IS NOT NULL) OR (status <> 'PAID')`.
- `chk_invoices_cancelled_timestamp`: `(status = 'CANCELLED' AND cancelled_at IS NOT NULL) OR (status <> 'CANCELLED')`.

### 4.8 `invoice_files`, `invoice_status_history`, `fiscal_reports`, `notifications`
- `invoice_files`: `UNIQUE (invoice_id, file_type)` garante no máximo 1 arquivo `PDF` e 1 arquivo `XML` por nota, com `CHECK (file_size_bytes > 0 AND file_size_bytes <= 10485760)`.
- `invoice_status_history`: trilha de auditoria append-only (`previous_status`, `new_status`, `changed_by`, `reason`, `created_at`).
- `fiscal_reports`: histórico de exportações `CSV`, `ZIP`, `PDF` com arquivo persistido para download posterior.
- `notifications`: alertas reais vinculados ao usuário (e opcionalmente à nota fiscal).

---

## 5. Estratégia de Índices e Desempenho

Os índices foram planejados exclusivamente para os padrões de consulta reais da aplicação:
1. **Listagem paginada e filtros de notas** (`Controle de Notas`, `Dashboard`, `Relatórios`):
   - `idx_invoices_unit_competence_status`: `(unit_id, competence_month DESC, status, operation_type) WHERE deleted_at IS NULL`
   - `idx_invoices_issue_date`: `(issue_date DESC) WHERE deleted_at IS NULL`
   - `idx_invoices_number_prefix`: `(invoice_number text_pattern_ops) WHERE deleted_at IS NULL` (acelera filtro por prefixo de número)
   - `idx_invoices_issuer_id` e `idx_invoices_recipient_id` (joins e busca por participante)
2. **Busca global por nome ou CNPJ/CPF**:
   - `idx_fiscal_parties_legal_name_trgm` com `GIN (legal_name gin_trgm_ops)` (extensão `pg_trgm`) para busca parcial instantânea no campo de pesquisa global da Topbar.
3. **Autenticação e segurança**:
   - `idx_refresh_tokens_user_active` em `(user_id) WHERE revoked_at IS NULL`
   - `idx_password_reset_tokens_user` em `(user_id, expires_at DESC) WHERE used_at IS NULL`
4. **Notificações não lidas (sino do topo)**:
   - `idx_notifications_user_unread` em `(user_id, created_at DESC) WHERE is_read = FALSE`
5. **Auditoria e relatórios**:
   - `idx_invoice_status_history_invoice` em `(invoice_id, created_at DESC)`
   - `idx_fiscal_reports_unit_created` em `(unit_id, created_at DESC)`

---

## 6. Padrões de Segurança, Transações e Evolução

1. **Segurança no Banco**:
   - Senhas nunca armazenadas em claro (Argon2id/bcrypt no backend).
   - Tokens de refresh e reset armazenados como SHA-256 (`CHAR(64)`).
   - Uso recomendado de role de aplicação PostgreSQL com privilégios mínimos (`SELECT, INSERT, UPDATE, DELETE` nas tabelas da aplicação; sem `SUPERUSER`), e usuário separado para execução de migrações Alembic.
2. **Integridade Transacional (ACID)**:
   - Upload de nota fiscal executa em uma única transação: upsert do participante (`fiscal_parties`) -> inserção da nota (`invoices`) -> gravação de metadados de arquivo (`invoice_files`) -> registro inicial em `invoice_status_history` -> notificação (`notifications`). Se a gravação em disco ou banco falhar, ocorre rollback e limpeza do arquivo temporário.
   - Mudança de status (`Pendente` -> `Pago` ou `Cancelada`) usa lock otimista/linha (`SELECT ... FOR UPDATE`) para evitar condições de corrida simultâneas.
3. **Evolução Controlada**:
   - Toda alteração estrutural futura deve ser feita exclusivamente via migrações versionadas do **Alembic** (`backend/alembic/versions`), mantendo compatibilidade retroativa (expand/contract pattern) antes de remover colunas ou restrições em produção.
   - Se a empresa abrir filiais no futuro, basta inserir novos registros em `company_units` e habilitar o seletor de unidade na interface, sem refatoração do banco.
