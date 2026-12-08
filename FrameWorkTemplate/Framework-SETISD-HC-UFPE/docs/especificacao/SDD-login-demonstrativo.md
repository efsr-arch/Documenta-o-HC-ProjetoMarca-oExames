# SDD complementar — Login individual demonstrativo

## Objetivo e limites

Preservar a tela e o fluxo institucional do framework e substituir o seletor de identidade da variante demonstrativa por credenciais sintéticas individuais. O perfil decorre do vínculo local associado ao principal autenticado, nunca de uma escolha do formulário. O formulário de solicitação de acesso da F04.2 continua disponível.

As credenciais de demonstração ficam em módulo separado, carregado somente quando `VITE_SIGEX_DEMO=1`, sem endpoint, token, cookie, persistência ou chamada institucional. A variante institucional continua usando `/api/login`, restauração e renovação existentes. A autenticação definitiva, persistência e autorização de servidor permanecem escopo F07.

## Contratos e regras

- Identidade demonstrativa: identificador de login único, senha sintética, identificador estável, nome e vínculo `perfil/setor/ativo`.
- Usuários iniciais: `marcadora01` e `marcadora02` (Marcadoras em setores diferentes), `coordenadora` (setor A) e `admin` (Administrador SETISD). Contas inativa e sem vínculo preservam cenários de autorização/provisionamento.
- A senha é validada antes de consultar/publicar o vínculo. Credencial inválida e vínculo ausente/inativo produzem mensagem neutra e não abrem sessão.
- A identidade individual autenticada é a chave dos registros de operação/histórico. A sessão é derivada do vínculo autorizado e reutiliza `pode`.
- Solicitação pendente não modifica diretório, credencial, vínculo ou sessão.
- O login institucional preserva campos, mensagens e requisições originais. Nenhum seletor de perfil/identidade aparece.
- Logout encerra somente contexto atual; restauração e renovação institucionais mantêm as salvaguardas R1/R2. Hosts da demo, institucional e F03 continuam distintos como mitigação R3, sem alegar isolamento definitivo de cookies.
- Credenciais sintéticas não são adequadas a uso real. Builds institucionais não devem conter os valores secretos demonstrativos.

## Aceite

1. Os quatro logins aprovados identificam automaticamente papel, setor e vínculo corretos.
2. Duas marcadoras são principals diferentes e têm escopos setoriais separados.
3. Senha inválida, conta inativa, sem vínculo ou solicitação pendente não autenticam, não liberam rota privada e apresentam resposta que não enumera contas.
4. A tela institucional permanece visualmente original e encaminha credenciais ao backend existente; parâmetros de browser não habilitam demo.
5. Solicitar acesso continua navegável e funcional apenas na variante demonstrativa, sem login automático.
6. Logout, renovação/restauração, F01–F03, isolamento e suíte F04.1/F04.2 continuam cobertos.
7. Builds demo e institucional, typecheck, auditor SETISD 11/11, Docker e health checks passam. Capturas desktop 1280 e celular 390 px não apresentam overflow.

## Testes

RED: testes de domínio para credenciais, perfil derivado, identidade distinta, vínculo negado, erro neutro e separação de variante; navegador com login por senha para Marcadora, Coordenadora, SETISD e isolamento setorial, mais solicitação de acesso. Asserções esperam falhar antes da correção porque o contrato de credenciais ainda não existe e a UI contém seletor.

GREEN/REFACTOR: corrigir somente autenticação demonstrativa e integração da tela, preservando login institucional e política centralizada; repetir a suíte frontend, Chromium (mínimo 28), backend (9), testes defensivos R1/R2/R3, typecheck, builds, auditor, Docker/health e evidência visual.

## Organização Git proposta

Manter o checkpoint F04.1 `3ac34a7`. Após homologação, criar dois commits locais: (1) escopo F04.2 original (SDD, formulário, domínio/store, rota e testes próprios); (2) ajuste de login demonstrativo e adaptações necessárias dos testes de acesso/solicitação. A separação final será conferida no diff, sem reescrever histórico e sem criar commits nesta etapa.

## Registro da retomada

| Etapa | Resultado |
| --- | --- |
| Recuperação | Branch `feat/gestao-coordenacao`, HEAD `3ac34a7`. A F04.2 já tinha Approve registrado. O SDD complementar, o login individual, a retirada do seletor e os testes iniciais estavam no worktree. |
| RED | A imagem anterior fez chamadas a `/api/users/me`, `/api/token/refresh` e `/api/logout` durante o cenário demonstrativo com token sintético preexistente. |
| GREEN e REFACTOR | A variante demo ignora a sessão institucional e encerra a sessão em memória, inclusive em logout repetido. Uma tentativa abortada não limpa o contexto de outra. A opção de lembrar a sessão aparece no institucional. |
| Revisão independente | Approve para homologação após corrigir o isolamento da autenticação. |
| Validação | Frontend 68/68, Chromium 32/32 com R1, R2 e R3, backend 9/9 com seis avisos preexistentes, typecheck, builds Docker, Compose, `git diff --check` e auditor SETISD 11/11. Health dos três ambientes com SQLite conectado e AGHU desativado. A varredura dos ativos do build institucional passou. Login e formulário conferidos a 1280 e 390 px. |
| Homologação | Demonstração em `http://127.0.0.3:18063/login`, variante institucional com autenticação mock em `http://127.0.0.4:18064/login` e referência F03 em `http://127.0.0.1:18062/login`. A aprovação da equipe está pendente. |
