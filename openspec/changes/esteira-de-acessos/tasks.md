# Tasks

> Regras que valem para todas as tarefas: não alterar `dados/`, `nimbus/` nem `testes/` (conferir com `git diff --stat 9acdff9 -- dados nimbus testes`, que deve vir vazio); não importar nada de `nimbus/` (`grep -rn "nimbus" esteira/ | grep -i import` deve vir vazio); ler o diretório só pelo MCP. Cada grupo termina com o checkpoint **[Revisão]** do líder técnico, que confere o grupo contra specs e design antes do próximo.

## 1. Fundação do projeto

- [x] 1.1 Criar `AGENTS.md` (regras do projeto: pastas intocáveis, sem import de `nimbus/`, MCP obrigatório, contrato da API, as cinco garantias, papel do revisor) e `CLAUDE.md` como link simbólico para ele; verificar com `git ls-files -s CLAUDE.md` mostrando modo `120000`
- [x] 1.2 Adicionar ao `pyproject.toml` `google-adk==2.16.0` (versão exata, série 2, ≥ 2.2.0) e `python-dotenv`; verificar que `uv sync` termina sem erro e que `uv run python -c "import google.adk, sys; print(google.adk.__version__)"` imprime `2.16.0`
- [x] 1.3 Criar `.env.example` com `GOOGLE_API_KEY=`, `GOOGLE_GENAI_USE_VERTEXAI=FALSE`, `ESTEIRA_MODELO=gemini-3.5-flash-lite`, `NIMBUS_SISTEMAS_URL=http://localhost:8100` e `NIMBUS_DIRETORIO_URL=http://localhost:8765/mcp`, sem nenhum segredo; verificar que `.env` continua no `.gitignore` e que `git check-ignore .env` confirma
- [x] 1.4 Criar o esqueleto do pacote `esteira/` (layout da D1) com `config.py`, que carrega o `.env` e expõe URLs, modelo e `var/esteira.db`, e `__main__.py`, que sobe o uvicorn em `127.0.0.1:8000`; verificar que `uv run python -m esteira` sobe e responde 404 em `/`
- [ ] 1.5 [Revisão] Conferir 1.1–1.4: versão exata fixada, nenhum segredo, symlink válido, pastas protegidas intocadas

## 2. Spike do ADK 2 (retira o risco antes de construir)

- [x] 2.1 Escrever `scripts/spike_workflow.py`, um workflow mínimo sem LLM: um nó faz fan-out para 4 nós com `asyncio.sleep(0.8)` e um nó irmão que emite `RequestInput`, todos convergindo num `JoinNode`. Rodá-lo com `Runner` + `SqliteSessionService` e confirmar: (a) os 4 ramos terminam antes de `run_async` retornar; (b) o evento traz `interrupt_id`; (c) a retomada com `FunctionResponse(name="adk_request_input", id=interrupt_id)` num **novo processo** completa o `JoinNode`
- [x] 2.2 Registrar no `design.md` (D4/D8) o que o spike confirmou ou refutou, inclusive se o `JoinNode` preserva as saídas dos ramos entre invocações e qual plano B foi adotado; verificar que o design reflete o comportamento observado

## 3. Política e e-mail (Garantia 1)

- [x] 3.1 Implementar `esteira/politica.py` com `calcular_acessos(time, nivel)`, que lê `dados/politica.json` e soma os três blocos sem repetir, `separar_sensiveis(acessos)` e `universo_revogacao()`; verificar com `uv run python -c` que risco/pleno e plataforma/senior batem exatamente com os cenários de `specs/politica-de-acessos`
- [x] 3.2 Implementar `esteira/email.py` com `derivar_email(nome)` (NFKD, sem acento, minúsculas, primeiro e último token, `@nimbus.dev`); verificar com "Ana Maria Conceição Araújo" → `ana.araujo@nimbus.dev`, "Carla Mendes" → `carla.mendes@nimbus.dev` e "Beatriz Nunes" → `beatriz.nunes@nimbus.dev`
- [x] 3.3 Escrever a subseção "Garantia 1" do README apontando `esteira/politica.py` e o nó `calcular_politica`, e explicar por que o modelo não decide acesso; verificar que os caminhos citados existem
- [ ] 3.4 [Revisão] Conferir que nada em `politica.py` importa `nimbus/` e que a saída do agente (grupo 5) não tem campo de acessos

## 4. Clientes dos sistemas: idempotência e retentativa (Garantias 3 e 5)

- [x] 4.1 Implementar `esteira/sistemas/_http.py`: `httpx.AsyncClient` com timeout de 30 s e `executar_com_retentativa`, que repete em 5xx, timeout e erro de conexão com backoff exponencial e jitter (0,5 s → 8 s, até 10 tentativas), trata 4xx como resultado e chama um callback de auditoria por tentativa; verificar com `POST /admin/falhas {"github": {"modo": "indisponivel", "vezes": 2}}` mais um PUT que conclui na 3ª tentativa
- [x] 4.2 Implementar `sistemas/email.py` (criar: 201/409 = ok; revogar: 204/404 = ok); verificar com `grava_e_falha` ligado que o registro mostra `criado` seguido de `ja_existia` e nenhum `duplicado`
- [x] 4.3 Implementar `sistemas/github.py` (PUT/DELETE por time; listar para o desligamento); verificar que repetir não altera `GET /admin/estado`
- [x] 4.4 Implementar `sistemas/chat.py` com `Idempotency-Key` determinística por `(pedido_id, canal, email)`, igual em todas as tentativas; verificar com `{"chat": {"modo": "grava_e_falha", "vezes": 1}}` que o consolidado mostra 1 registro e o registro não tem `duplicado`
- [x] 4.5 Implementar `sistemas/nuvem.py`: atribuir faz GET por e-mail antes de cada tentativa e pula o POST se o papel já existe; revogar faz GET, DELETE de cada id da pessoa (404 = ok) e repete até a lista vir vazia; verificar com `{"nuvem": {"modo": "grava_e_falha", "vezes": 1}}` uma atribuição por papel e nenhum `duplicado`
- [x] 4.6 Escrever as subseções "Garantia 3" e "Garantia 5" do README com a tabela de idempotência por sistema (D6) e a estratégia de revogação (D7), apontando os arquivos; verificar que os trechos citados existem
- [ ] 4.7 [Revisão] Ler o código procurando qualquer caminho que crie o repetido e limpe depois (proibido), timeout curto, ou remoção que não seja filtrada pelo e-mail da pessoa

## 5. Diretório MCP e agente intérprete

- [x] 5.1 Implementar `esteira/diretorio.py`, um cliente MCP (`mcp.ClientSession` + `streamablehttp_client` em `NIMBUS_DIRETORIO_URL`) com `listar_times`, `consultar_time`, `listar_cargos` e `consultar_colaborador`; verificar que cada chamada aparece em `var/diretorio-consultas.log` e que não existe leitura de `dados/diretorio.json` (`grep -rn diretorio.json esteira/` vazio)
- [x] 5.2 Implementar os modelos Pydantic em `esteira/modelos.py`: `PedidoExtraido` (`tipo`, `pessoa`, `time`, `cargo`, `nivel`, `time_citado`, `cargo_citado`, `nivel_citado`) e os objetos da API; verificar que o schema não aceita campo de acessos
- [x] 5.3 Implementar `esteira/agente.py`: `LlmAgent` com `output_schema=PedidoExtraido`, modelo de `ESTEIRA_MODELO`, instrução em português com o catálogo de ids vindo do state (preenchido via MCP), a regra "não invente, deixe null" e o histórico de perguntas e respostas do RH; configurar retentativa de 429/503 do Gemini; verificar com os 6 textos do fluxo do avaliador que a extração bate com os cenários de `specs/interpretacao-de-pedidos` (registrar a saída num script `scripts/testar_agente.py`)
- [x] 5.4 Escrever no README (Arquitetura) a descrição do agente e o motivo de usar uma chamada sem ferramentas com catálogo do MCP (D2); verificar a coerência com o código
- [ ] 5.5 [Revisão] Confirmar que o modelo nunca produz e-mail nem acessos, que time e cargo inexistentes viram `null` + `*_citado`, e que não há leitura direta do JSON do diretório

## 6. Workflow ADK (Garantias 2 e 4)

- [x] 6.1 Implementar `esteira/repositorio.py` (SQLite em `var/esteira.db`: tabelas `pedidos`, `pendencias`, `trilha`) e `esteira/auditoria.py` com `registrar(pedido_id, etapa, detalhe)`; verificar criando um pedido fictício, reabrindo o processo e lendo de volta
- [x] 6.2 Implementar em `esteira/workflow.py` os nós de entrada `preparar_catalogo` → `interpretar` → `registrar_extracao` → `validar` → (`perguntar_rh` com `RequestInput` tipo `dado_faltante`, em laço de volta a `interpretar`); verificar que o texto do Rodrigo pausa com a pergunta do time, que "time Jurídico" gera nova pendência com id diferente e que "time de Dados" segue adiante, sem nenhuma escrita nos sistemas até lá (`GET /admin/registro` só com GETs ou vazio)
- [x] 6.3 Implementar o ramo de admissão: `calcular_politica` com fan-out para `prov_email`, `prov_github`, `prov_chat`, `prov_nuvem` e para o ramo `sensiveis` (`pedir_aprovacao` com `RequestInput` tipo `aprovacao`, payload com gestor e sensíveis → `prov_sensiveis`), todos convergindo num `JoinNode` → `concluir`; adicionar `RetryConfig` nos nós de sistema; verificar com a Carla que conclui sem pendência e que o registro tem intervalos sobrepostos entre sistemas diferentes
- [x] 6.4 Verificar a Garantia 2 com a Beatriz: a pendência identifica Sofia Arantes; o estado mostra os não sensíveis e não mostra `infraestrutura` nem `deploy-producao`; `aprovado: false` conclui e o verificador com `--sem-sensiveis` sai com 0
- [x] 6.5 Implementar o ramo de desligamento: `calcular_revogacao`, fan-out para `rev_email`, `rev_github`, `rev_chat` e `rev_nuvem`, `JoinNode` e `concluir`; verificar que o Marcos sai com `--desligado` = 0 e a Priscila intacta, e depois que a Priscila desligada com e-mail indisponível 2x sai com `--desligado` = 0
- [x] 6.6 Escrever no README a seção Arquitetura (grafo da D4, cada nó e o motivo) e as subseções "Garantia 2" e "Garantia 4", apontando `esteira/workflow.py`; verificar que os nomes de nós citados existem no código
- [ ] 6.7 [Revisão] Conferir que o ramo de aprovação é irmão dos ramos de sistema (a pausa não bloqueia os não sensíveis), que a junção espera todos e que a retomada não refaz escritas já feitas (registro depois da aprovação só com chamadas dos sensíveis)

## 7. Trilha de auditoria

- [x] 7.1 Implementar `AuditoriaPlugin(BasePlugin)` (mensagens do usuário, eventos `RequestInput`, erros) e as gravações explícitas em código (pedido estruturado, lista da política, decisão do gestor, cada tentativa HTTP com sistema, operação, recurso, tentativa, status e resultado); verificar que a trilha do Tiago traz o pedido estruturado, a decisão e as chamadas
- [x] 7.2 Documentar no README (Arquitetura) a divisão plugin × código e o motivo (a saída do agente não chega ao plugin como saída de nó); verificar a coerência com o código
- [ ] 7.3 [Revisão] Conferir que a trilha está toda em disco e ordenada, e que cada item tem `horario`, `etapa` e `detalhe`

## 8. API e retomada

- [x] 8.1 Implementar `esteira/servico.py`: `App`, `Runner` e `SqliteSessionService`, mais `abrir(texto)` e `responder(pedido_id, pendencia_id, resposta)`. Responder procura a pendência aberta (409 se não existir), fecha a pendência e só então retoma com `FunctionResponse(name="adk_request_input", id=interrupt_id)` e o `invocation_id`. Depois, deriva situação, pendência e acessos dos eventos e do repositório, com um lock global; verificar que a segunda resposta igual devolve 409 sem chamada nova em `/admin/registro`
- [x] 8.2 Implementar `esteira/api.py` com as 4 rotas e os códigos exatos (201, 200, 404, 409, 422) e o objeto `{pedido_id, situacao, pendencia, pedido, acessos}`; na aprovação, `gestor` e `acessos_sensiveis`; verificar cada rota com `curl` contra `specs/api-de-pedidos`
- [x] 8.3 Verificar o reinício com o Tiago: abrir o pedido, ver a pendência, parar a API com Ctrl+C, subir com `uv run python -m esteira`, conferir que `GET /pedidos/{id}` mostra a mesma pendência, responder `aprovado: true`, rodar o verificador sem flag (0) e reenviar a resposta (409, sem mudança)
- [x] 8.4 Escrever a seção "Como rodar" do README (pré-requisitos, variáveis do `.env`, os três comandos em terminais separados a partir da raiz) e a subseção de limitações do ADK encontradas e contornos; verificar seguindo o README num clone limpo
- [ ] 8.5 [Revisão] Conferir o contrato campo a campo contra `docs/enunciado.md` (Contrato da API)

## 9. Validação integrada: fluxo do avaliador

- [x] 9.1 Escrever `scripts/fluxo_avaliador.py`, que executa os passos 1–11 do enunciado contra a API e os serviços (reset, Carla, Rodrigo + Jurídico + Dados, Beatriz recusa, Tiago com pausa manual para reinício, Renata com falhas, Marcos, Priscila com falha de e-mail, trilha do Tiago, log do diretório). O script roda o `nimbus-verificar` e checa sobreposição de intervalos e ausência de `duplicado` no registro; verificar com execução completa sem nenhuma falha
- [x] 9.2 Rodar o passo 12 do enunciado: versão exata do ADK; `git diff` vazio em `dados/ nimbus/ testes/` contra o commit base `9acdff9`; nenhuma chave versionada (`git grep -n -E "AI[z]a[0-9A-Za-z_-]{35}"` vazio); política calculada em código; diretório por MCP; README com Arquitetura, Garantias e Como rodar, e todos os caminhos citados existindo; verificar com um checklist registrado na resposta da revisão
- [ ] 9.3 [Revisão final] Revisão de código do líder técnico sobre todo o diff (correção, garantias, contrato) com `openspec validate esteira-de-acessos --strict` passando; registrar achados e correções

## Workflow follow-up

- Fazer o fork público, empurrar tudo na branch `main` e entregar o link.
- Arquivar a change com `openspec archive esteira-de-acessos` depois da revisão final aprovada.
