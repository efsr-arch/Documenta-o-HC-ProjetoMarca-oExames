# SIGEx-HC · Auditoria de dependências da F04.1

## Comparação reproduzida

Comparei a F03 no commit `d6ee42b` e os arquivos locais da F04.1. `package.json` e `package-lock.json` são idênticos byte a byte. SHA-256 do lockfile: `a217c34471ab84bd05cd2edc5be452b376574acfcf73d80fd69ef15d6df59c3a`.

Em dois diretórios isolados, usei Node 22.23.1, npm 10.9.8 e o registro público npm. Executei `npm ci --ignore-scripts --no-audit --fund=false`, `npm audit --json` e `npm audit --omit=dev --json`. O código 1 dos comandos de auditoria indica alertas. Os JSONs de cada recorte coincidiram integralmente entre os dois ambientes.

| Recorte | F03 | F04.1 | Alteração |
| --- | --- | --- | --- |
| Completo | 15 alertas (13 altos, 2 moderados) | 15 alertas (13 altos, 2 moderados) | Nenhuma |
| Árvore sem dev segundo o npm | 10 alertas (9 altos, 1 moderado) | 10 alertas (9 altos, 1 moderado) | Nenhuma |

Os 15 alertas são entradas por pacote, incluindo avisos herdados. A classificação Prod indica presença no recorte `npm audit --omit=dev`, inclusive bibliotecas usadas somente no build ou instaladas como dependências de um pacote de produção. O runtime Docker final copia o bundle estático e usa Python/FastAPI. Dev ou uso de build dependem do caminho real de execução. A avaliação abaixo se baseia na arquitetura e nos imports observados, sem teste ativo das vulnerabilidades.

## Pacotes sinalizados

| Pacote · versão | Severidade npm | Origem | Recorte | Correção indicada | Aplicabilidade no SIGEx-HC |
| --- | --- | --- | --- | --- | --- |
| `@vee-validate/zod@4.15.1` | Alta | Direta | Prod | Compatibilidade com Zod corrigido ou troca do adaptador | O adaptador é usado no formulário de exemplo; herda a condição do Zod. |
| `@vue/server-renderer@3.5.22` | Alta | Transitiva | Prod | ≥ 3.5.42, alinhada ao Vue | O deploy serve a SPA compilada, sem renderização Vue no servidor. |
| `axios@1.13.2` | Alta | Direta | Prod | ≥ 1.20.0 | O navegador usa Axios em produção com URLs locais. Avisos do adaptador HTTP/HTTP2, proxy e streams de Node não correspondem ao runtime da SPA. Os avisos que afetam configuração, respostas e adaptadores de navegador exigem prioridade de atualização, mesmo sem uma origem de entrada não confiável identificada para essas opções. |
| `brace-expansion@2.0.2` | Alta | Transitiva | Dev | ≥ 2.1.7 na série 2 | Ferramenta transitiva usada em padrões da árvore de build. O fluxo normal usa padrões controlados pelo repositório. |
| `esbuild@0.21.5` | Moderada | Transitiva | Dev | ≥ 0.25.0; npm propõe Vite 8.4.1 | Usado no build e em desenvolvimento. A homologação Docker serve artefatos estáticos pelo FastAPI. |
| `follow-redirects@1.15.11` | Moderada | Transitiva | Prod | ≥ 1.16.0, conferir resolução do Axios | O caminho afetado é o adaptador Node. A SPA faz as requisições no navegador. |
| `form-data@4.0.4` | Alta | Transitiva | Prod | ≥ 4.0.6 | A cadeia vem do Axios. A importação lê CSV localmente no navegador e não usa esse pacote para transmitir multipart. |
| `minimatch@9.0.5` | Alta | Transitiva | Dev | ≥ 11.0.8 para cobrir todos os intervalos reportados nessa árvore; validar os pais | Globs pertencem ao build. Não há recebimento de padrões externos pelo runtime da aplicação. |
| `nanoid@3.3.11` | Alta | Transitiva | Prod | ≥ 3.3.18 na série 3 | Cadeia de ferramentas. Não foi identificado uso pela aplicação para geração de identificadores ou tamanhos controlados pela interface. |
| `postcss@8.5.6` | Alta | Transitiva | Prod | ≥ 8.5.23 | Processamento CSS de repositório no build. A aplicação não aceita CSS ou mapas de código fornecidos pela interface. |
| `rollup@4.52.5` | Alta | Transitiva | Dev | ≥ 4.59.0 | Empacotador do build com entradas de origem controladas. A SPA publicada não empacota entrada em tempo de execução. |
| `source-map-js@1.2.1` | Alta | Transitiva | Prod | ≥ 1.2.2 | Processamento de mapas na cadeia CSS/build. O aplicativo não ingere mapas fornecidos pela interface. |
| `vite@5.4.21` | Alta | Direta | Dev | npm propõe 8.4.1, mudança major | Servidor de desenvolvimento e build. A homologação usa FastAPI para arquivos estáticos e o Vite de testes fica em loopback. Parte dos avisos depende de Windows. |
| `vue@3.5.22` | Alta | Direta | Prod | Atualizar Vue e @vue/server-renderer em conjunto; renderer ≥ 3.5.42 | O alerta é transitivo do renderer. A aplicação publica uma SPA sem SSR Vue. |
| `zod@3.25.76` | Alta | Direta | Prod | ≥ 4.6.6, mudança major | O formulário de exemplo valida dados com Zod 3. A F04.1 não adiciona schemas Zod ou coleções públicas. A migração deve rever o caminho existente e o adaptador. |

Todos os pacotes da tabela já estavam sinalizados na F03. A coluna de correção indica alvo para investigação, conforme intervalos do registro e sugestão do npm. A compatibilidade e a resolução final da árvore ainda precisam ser verificadas em um checkpoint próprio. O npm marca `zod` e `@vee-validate/zod` sem correção automática para a árvore atual.

## Avisos individuais do registro

Os GHSA identificam as ocorrências de origem. A severidade é a do aviso individual. O piso é a primeira versão fora do intervalo afetado indicado pelo registro no recorte observado. Os avisos herdados usam o contexto do pacote consumidor descrito acima.

| Pacote | Severidade | Piso indicado | GHSA |
| --- | --- | --- | --- |
| `@vue/server-renderer` | Alta | `3.5.42` | [GHSA-g2v6-rqmx-r4w6](https://github.com/advisories/GHSA-g2v6-rqmx-r4w6) |
| `axios` | Moderada | `1.15.0` | [GHSA-3p68-rc4w-qgx5](https://github.com/advisories/GHSA-3p68-rc4w-qgx5) |
| `axios` | Moderada | `1.15.1` | [GHSA-w9j2-pvgh-6h63](https://github.com/advisories/GHSA-w9j2-pvgh-6h63) |
| `axios` | Alta | `1.15.1` | [GHSA-pmwg-cvhr-8vh7](https://github.com/advisories/GHSA-pmwg-cvhr-8vh7) |
| `axios` | Moderada | `1.15.2` | [GHSA-3w6x-2g7m-8v23](https://github.com/advisories/GHSA-3w6x-2g7m-8v23) |
| `axios` | Baixa | `1.15.1` | [GHSA-xhjh-pmcv-23jw](https://github.com/advisories/GHSA-xhjh-pmcv-23jw) |
| `axios` | Moderada | `1.15.1` | [GHSA-445q-vr5w-6q77](https://github.com/advisories/GHSA-445q-vr5w-6q77) |
| `axios` | Moderada | `1.15.1` | [GHSA-m7pr-hjqh-92cm](https://github.com/advisories/GHSA-m7pr-hjqh-92cm) |
| `axios` | Moderada | `1.15.1` | [GHSA-5c9x-8gcm-mpgx](https://github.com/advisories/GHSA-5c9x-8gcm-mpgx) |
| `axios` | Moderada | `1.15.1` | [GHSA-vf2m-468p-8v99](https://github.com/advisories/GHSA-vf2m-468p-8v99) |
| `axios` | Alta | `1.15.1` | [GHSA-pf86-5x62-jrwf](https://github.com/advisories/GHSA-pf86-5x62-jrwf) |
| `axios` | Alta | `1.15.1` | [GHSA-6chq-wfr3-2hj9](https://github.com/advisories/GHSA-6chq-wfr3-2hj9) |
| `axios` | Moderada | `1.15.1` | [GHSA-xx6v-rp6x-q39c](https://github.com/advisories/GHSA-xx6v-rp6x-q39c) |
| `axios` | Alta | `1.13.5` | [GHSA-43fc-jf86-j433](https://github.com/advisories/GHSA-43fc-jf86-j433) |
| `axios` | Alta | `1.15.2` | [GHSA-q8qp-cvcw-x6jj](https://github.com/advisories/GHSA-q8qp-cvcw-x6jj) |
| `axios` | Moderada | `1.15.0` | [GHSA-fvcv-3m26-pcqx](https://github.com/advisories/GHSA-fvcv-3m26-pcqx) |
| `axios` | Moderada | `1.15.1` | [GHSA-62hf-57xw-28j9](https://github.com/advisories/GHSA-62hf-57xw-28j9) |
| `axios` | Alta | `1.16.0` | [GHSA-hfxv-24rg-xrqf](https://github.com/advisories/GHSA-hfxv-24rg-xrqf) |
| `axios` | Alta | `1.16.0` | [GHSA-777c-7fjr-54vf](https://github.com/advisories/GHSA-777c-7fjr-54vf) |
| `axios` | Alta | `1.16.0` | [GHSA-p92q-9vqr-4j8v](https://github.com/advisories/GHSA-p92q-9vqr-4j8v) |
| `axios` | Alta | `1.16.0` | [GHSA-j5f8-grm9-p9fc](https://github.com/advisories/GHSA-j5f8-grm9-p9fc) |
| `axios` | Alta | `1.15.2` | [GHSA-3g43-6gmg-66jw](https://github.com/advisories/GHSA-3g43-6gmg-66jw) |
| `axios` | Alta | `1.16.0` | [GHSA-35jp-ww65-95wh](https://github.com/advisories/GHSA-35jp-ww65-95wh) |
| `axios` | Moderada | `1.16.0` | [GHSA-898c-q2cr-xwhg](https://github.com/advisories/GHSA-898c-q2cr-xwhg) |
| `axios` | Moderada | `1.18.0` | [GHSA-mmx7-hfxf-jppx](https://github.com/advisories/GHSA-mmx7-hfxf-jppx) |
| `axios` | Moderada | `1.18.0` | [GHSA-pmv8-rq9r-6j72](https://github.com/advisories/GHSA-pmv8-rq9r-6j72) |
| `axios` | Moderada | `1.18.0` | [GHSA-mwf2-3pr3-8698](https://github.com/advisories/GHSA-mwf2-3pr3-8698) |
| `axios` | Moderada | `1.18.0` | [GHSA-7q8q-rj6j-mhjq](https://github.com/advisories/GHSA-7q8q-rj6j-mhjq) |
| `axios` | Moderada | `1.18.0` | [GHSA-jqh4-m9w3-8hp9](https://github.com/advisories/GHSA-jqh4-m9w3-8hp9) |
| `axios` | Moderada | `1.18.0` | [GHSA-42h9-826w-cgv3](https://github.com/advisories/GHSA-42h9-826w-cgv3) |
| `axios` | Moderada | `1.20.0` | [GHSA-vh66-26gq-q6x8](https://github.com/advisories/GHSA-vh66-26gq-q6x8) |
| `axios` | Moderada | `1.20.0` | [GHSA-9fr6-4gfg-395g](https://github.com/advisories/GHSA-9fr6-4gfg-395g) |
| `axios` | Alta | `1.20.0` | [GHSA-3pq3-5fj3-cg6v](https://github.com/advisories/GHSA-3pq3-5fj3-cg6v) |
| `axios` | Alta | `1.20.0` | [GHSA-542g-h47m-68v8](https://github.com/advisories/GHSA-542g-h47m-68v8) |
| `axios` | Moderada | `1.20.0` | [GHSA-j8rh-479h-cp32](https://github.com/advisories/GHSA-j8rh-479h-cp32) |
| `axios` | Moderada | `1.20.0` | [GHSA-4hqw-qxg8-jxx2](https://github.com/advisories/GHSA-4hqw-qxg8-jxx2) |
| `brace-expansion` | Moderada | `2.0.3` | [GHSA-f886-m6hf-6m8v](https://github.com/advisories/GHSA-f886-m6hf-6m8v) |
| `brace-expansion` | Alta | `2.1.2` | [GHSA-3jxr-9vmj-r5cp](https://github.com/advisories/GHSA-3jxr-9vmj-r5cp) |
| `brace-expansion` | Alta | `2.1.3` | [GHSA-mh99-v99m-4gvg](https://github.com/advisories/GHSA-mh99-v99m-4gvg) |
| `brace-expansion` | Alta | `2.1.4` | [GHSA-rgw5-rvv9-x895](https://github.com/advisories/GHSA-rgw5-rvv9-x895) |
| `brace-expansion` | Moderada | `2.1.7` | [GHSA-q2hr-2g5m-vwhr](https://github.com/advisories/GHSA-q2hr-2g5m-vwhr) |
| `brace-expansion` | Alta | `2.1.6` | [GHSA-qhr7-859c-m2p7](https://github.com/advisories/GHSA-qhr7-859c-m2p7) |
| `brace-expansion` | Alta | `2.1.5` | [GHSA-6j4f-fj2g-mc7p](https://github.com/advisories/GHSA-6j4f-fj2g-mc7p) |
| `esbuild` | Moderada | `0.24.3` | [GHSA-67mh-4wv8-2f99](https://github.com/advisories/GHSA-67mh-4wv8-2f99) |
| `follow-redirects` | Moderada | `1.15.12` | [GHSA-r4q5-vmmm-2653](https://github.com/advisories/GHSA-r4q5-vmmm-2653) |
| `form-data` | Alta | `4.0.6` | [GHSA-hmw2-7cc7-3qxx](https://github.com/advisories/GHSA-hmw2-7cc7-3qxx) |
| `minimatch` | Alta | `9.0.6` | [GHSA-3ppc-4f35-3m26](https://github.com/advisories/GHSA-3ppc-4f35-3m26) |
| `minimatch` | Alta | `9.0.7` | [GHSA-7r86-cg39-jmmj](https://github.com/advisories/GHSA-7r86-cg39-jmmj) |
| `minimatch` | Alta | `9.0.7` | [GHSA-23c5-xmqv-rm74](https://github.com/advisories/GHSA-23c5-xmqv-rm74) |
| `minimatch` | Moderada | `11.0.1` | [GHSA-g3hv-75wg-m249](https://github.com/advisories/GHSA-g3hv-75wg-m249) |
| `minimatch` | Moderada | `11.0.8` | [GHSA-c859-jr93-m5j4](https://github.com/advisories/GHSA-c859-jr93-m5j4) |
| `nanoid` | Alta | `3.3.16` | [GHSA-28wg-ghj8-5hjv](https://github.com/advisories/GHSA-28wg-ghj8-5hjv) |
| `nanoid` | Alta | `3.3.18` | [GHSA-2v37-7h3g-55p8](https://github.com/advisories/GHSA-2v37-7h3g-55p8) |
| `nanoid` | Alta | `3.3.12` | [GHSA-xwg4-73v4-xw9w](https://github.com/advisories/GHSA-xwg4-73v4-xw9w) |
| `postcss` | Moderada | `8.5.10` | [GHSA-qx2v-qp2m-jg93](https://github.com/advisories/GHSA-qx2v-qp2m-jg93) |
| `postcss` | Alta | `8.5.12` | [GHSA-6g55-p6wh-862q](https://github.com/advisories/GHSA-6g55-p6wh-862q) |
| `postcss` | Moderada | `8.5.23` | [GHSA-fxqj-rqcc-2cmp](https://github.com/advisories/GHSA-fxqj-rqcc-2cmp) |
| `postcss` | Alta | `8.5.18` | [GHSA-r28c-9q8g-f849](https://github.com/advisories/GHSA-r28c-9q8g-f849) |
| `rollup` | Alta | `4.59.0` | [GHSA-mw96-cpmx-2vgc](https://github.com/advisories/GHSA-mw96-cpmx-2vgc) |
| `source-map-js` | Alta | `1.2.2` | [GHSA-68fv-2mgg-jv7q](https://github.com/advisories/GHSA-68fv-2mgg-jv7q) |
| `vite` | Moderada | `6.4.2` | [GHSA-4w7w-66w2-5vf9](https://github.com/advisories/GHSA-4w7w-66w2-5vf9) |
| `vite` | Moderada | `6.4.3` | [GHSA-v6wh-96g9-6wx3](https://github.com/advisories/GHSA-v6wh-96g9-6wx3) |
| `vite` | Moderada | `6.4.4` | [GHSA-698v-4r3x-3vcv](https://github.com/advisories/GHSA-698v-4r3x-3vcv) |
| `vite` | Moderada | `6.4.4` | [GHSA-r825-w8mm-5pxw](https://github.com/advisories/GHSA-r825-w8mm-5pxw) |
| `vite` | Alta | `6.4.4` | [GHSA-587h-7wmj-h5pm](https://github.com/advisories/GHSA-587h-7wmj-h5pm) |
| `vite` | Baixa | `6.4.4` | [GHSA-9jrq-w75r-8gcw](https://github.com/advisories/GHSA-9jrq-w75r-8gcw) |
| `vite` | Moderada | `6.4.4` | [GHSA-rq7h-c2jc-7f22](https://github.com/advisories/GHSA-rq7h-c2jc-7f22) |
| `vite` | Moderada | `6.4.3` | [GHSA-fx2h-pf6j-xcff](https://github.com/advisories/GHSA-fx2h-pf6j-xcff) |
| `zod` | Alta | `4.6.6` | [GHSA-mrhx-c7xc-m3w5](https://github.com/advisories/GHSA-mrhx-c7xc-m3w5) |

Relações herdadas reportadas pelo npm: `@vee-validate/zod` ← `zod`, `@vue/server-renderer` ← `vue`, `vite` ← `esbuild`, `vue` ← `@vue/server-renderer`.

## Plano separado para aprovação

1. Atualizar Axios e validar login, renovação, logout e interceptadores nas duas variantes. Confirmar a resolução de follow-redirects e form-data no lockfile.
2. Planejar a migração major de Vite e do conjunto Vue/Tailwind, com validação de Node, ferramentas transitivas, build, Compose e paridade visual. Manter Vite limitado ao ambiente de desenvolvimento.
3. Validar Vue e renderer em conjunto. Planejar separadamente Zod 4 e um adaptador compatível, com regressão do formulário de exemplo.
4. Reexecutar npm audit completo e sem dev no lockfile candidato, além das suítes e do build. Submeter o diff das versões e o risco remanescente à aprovação antes de aplicar as atualizações nesta branch.
