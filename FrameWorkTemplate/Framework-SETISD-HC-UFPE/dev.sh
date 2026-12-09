#!/usr/bin/env bash
set -Eeuo pipefail
set -m

fail() {
    printf 'Erro: %s\n' "$*" >&2
    exit 1
}

mode=demo
case "${1:-}" in
    '') [[ $# -eq 0 ]] || fail "Uso: $0 [--institutional]" ;;
    --institutional)
        [[ $# -eq 1 ]] || fail "Uso: $0 [--institutional]"
        mode=institutional
        ;;
    *) fail "Uso: $0 [--institutional]" ;;
esac

cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
for tool in uv node npm curl mktemp; do
    command -v "$tool" >/dev/null || fail "Instale '$tool' antes de continuar."
done
(( BASH_VERSINFO[0] > 4 || (BASH_VERSINFO[0] == 4 && BASH_VERSINFO[1] >= 3) )) ||
    fail "É necessário Bash 4.3 ou superior."
node -e 'if (Number(process.versions.node.split(".")[0]) < 20) process.exit(1)' ||
    fail "É necessário Node.js 20 ou superior."

backend_host=127.0.0.1
frontend_host=localhost
if [[ $mode == demo ]]; then
    backend_host=127.0.0.14
    frontend_host=$backend_host
fi
backend="http://$backend_host:8000"
frontend="http://$frontend_host:5173"

# Testa o bind sem interferir em serviços de outros ambientes.
node --input-type=module - "$backend_host" "$frontend_host" <<'JS'
import { createServer } from 'node:net';
const [backendHost, frontendHost] = process.argv.slice(2);
for (const [host, port] of [[backendHost, 8000], [frontendHost, 5173]]) {
    await new Promise((resolve, reject) => {
        const server = createServer();
        server.once('error', error => reject(new Error(
            `Não foi possível usar ${host}:${port} (${error.code}).`
        )));
        server.listen(port, host, () => server.close(resolve));
    }).catch(error => {
        console.error(error.message);
        process.exit(1);
    });
}
JS

groups=()
demo_dir=
cleanup() {
    local pid attempt
    trap '' INT TERM
    for pid in "${groups[@]}"; do
        kill -TERM -- "-$pid" 2>/dev/null || true
    done
    for attempt in {1..50}; do
        local running=0
        for pid in "${groups[@]}"; do
            if kill -0 -- "-$pid" 2>/dev/null; then running=1; fi
        done
        (( running )) || break
        sleep 0.1
    done
    for pid in "${groups[@]}"; do
        kill -KILL -- "-$pid" 2>/dev/null || true
        wait "$pid" 2>/dev/null || true
    done
    if [[ -n $demo_dir ]]; then rm -rf -- "$demo_dir"; fi
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

printf 'Sincronizando dependências Python com uv.lock...\n'
uv sync --locked &
groups=("$!")
wait "${groups[0]}" || fail "Falha no uv sync --locked (Python 3.13 ou superior)."
groups=()

(
    cd frontend
    # O marcador é criado apenas depois de uma instalação completa via npm ci.
    lock_stamp=node_modules/.sigex-lock
    fingerprint=$(node -e '
        const fs = require("node:fs");
        const hash = require("node:crypto").createHash("sha256");
        for (const file of ["package.json", "package-lock.json"]) hash.update(fs.readFileSync(file));
        hash.update(JSON.stringify([process.version, process.platform, process.arch, process.argv[1]]));
        console.log(hash.digest("hex"));
    ' "$(npm --version)")
    matches_lockfile() {
        [[ -x node_modules/.bin/vite ]] &&
            npm ls --all --include=dev >/dev/null 2>&1 &&
            node <<'JS'
const fs = require('node:fs');
const { packages } = require('./package-lock.json');
for (const [directory, expected] of Object.entries(packages)) {
    if (!directory) continue;
    try {
        const installed = JSON.parse(fs.readFileSync(directory + '/package.json', 'utf8'));
        if (installed.version !== expected.version) process.exit(1);
    } catch (error) {
        if (!expected.optional || error.code !== 'ENOENT') process.exit(1);
    }
}
JS
    }
    if [[ ! -f $lock_stamp || $(< "$lock_stamp") != "$fingerprint" ]] ||
        ! matches_lockfile; then
        printf 'Sincronizando dependências do frontend com package-lock.json...\n'
        npm ci --include=dev
        printf '%s\n' "$fingerprint" > "$lock_stamp"
    fi
) &
groups=("$!")
wait "${groups[0]}" || fail "Falha ao verificar ou instalar dependências do frontend."
groups=()

export SIGEX_DEV_BACKEND_URL="$backend"
export VITE_SIGEX_DEMO=0
unset SIGEX_DEV_ENV_DIR SIGEX_DEMO_PROXY_TOKEN
if [[ $mode == demo ]]; then
    demo_dir=$(mktemp -d /tmp/sigex-dev.XXXXXXXX)
    mkdir "$demo_dir/vite"
    printf 'codigo,nome\n' > "$demo_dir/pacientes.csv"
    export VITE_SIGEX_DEMO=1 SIGEX_DEV_ENV_DIR="$demo_dir/vite"
    export PYTHON_DOTENV_DISABLED=1 ENV=development NODE_ENV=development
    export APP_DB_URL="sqlite+aiosqlite:///$demo_dir/app.db" SQLITE_DSN= SEED_DEMO=1
    export PACIENTE_PROVIDER_TYPE=CSV PACIENTE_CSV_PATH="$demo_dir/pacientes.csv"
    export POSTGRES_DSN= ORACLE_DSN= AD_URL= AD_BASEDN= AD_BIND_USER= AD_BIND_PASSWORD=
    export ALLOWED_ORIGINS="$frontend" LOG_LEVEL=info JWT_EXP_HOURS=24 REFRESH_TOKEN_EXP_DAYS=30
    JWT_SECRET=$(node -p 'require("node:crypto").randomBytes(32).toString("hex")')
    export JWT_SECRET
    SIGEX_DEMO_PROXY_TOKEN=$(node -p 'require("node:crypto").randomBytes(32).toString("hex")')
    export SIGEX_DEMO_PROXY_TOKEN
fi

printf 'Iniciando FastAPI e Vite (%s)...\n' "$mode"
uv run --locked --no-sync uvicorn src.main:app --host "$backend_host" --port 8000 --reload &
groups+=("$!")
(
    cd frontend
    exec npm run dev -- --host "$frontend_host" --port 5173 --strictPort --clearScreen false
) &
groups+=("$!")

ready=false
for (( deadline = SECONDS + 60; SECONDS < deadline; )); do
    for pid in "${groups[@]}"; do
        kill -0 "$pid" 2>/dev/null || fail "Um servidor encerrou durante a inicialização."
    done
    if curl --noproxy '*' -fsS --max-time 2 "$backend/api/health" >/dev/null 2>&1 &&
        curl --noproxy '*' -fsS --max-time 2 "$frontend/login" >/dev/null 2>&1 &&
        curl --noproxy '*' -fsS --max-time 2 "$frontend/src/main.ts" >/dev/null 2>&1 &&
        curl --noproxy '*' -fsS --max-time 2 "$frontend/api/health" >/dev/null 2>&1; then
        ready=true
        break
    fi
    sleep 0.5
done
"$ready" || fail "Os servidores não ficaram disponíveis no prazo. Consulte os logs acima."

printf '\nSIGEx-HC pronto (%s)\nFrontend: %s/login\nBackend:  %s/api/health\n' "$mode" "$frontend" "$backend"
if [[ $mode == demo ]]; then
    cat <<'CREDENTIALS'

Credenciais sintéticas (usuário / senha)
  marcadora01 / marcadora123     Marcadora
  marcadora02 / marcadora123     Marcadora
  marcadora03 / marcadora123     Marcadora do setor B (isolamento)
  coordenadora / coord123        Coordenação
  admin / admin                  Administração SETISD
  sem-vinculo / senha-demo       Sem vínculo
  recusa-demo / recusa123         Sem vínculo inicial (cenário de recusa)
  inativa / senha-demo           Marcadora inativa do setor A
CREDENTIALS
fi
printf '\nPressione Ctrl+C para encerrar os dois servidores.\n'
wait -n || fail "Um servidor encerrou com erro."
fail "Um servidor encerrou."
