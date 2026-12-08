# Design

## Context

O repositório base traz só o mundo externo (ver proposal.md, seção Why): `nimbus/sistemas.py` (porta 8100), `nimbus/diretorio_mcp.py` (MCP streamable-http em `:8765/mcp`) e `nimbus/verificar.py`. Restrições que moldam o desenho:

- `dados/`, `nimbus/`, `testes/` são intocáveis, e a solução **não importa nada de `nimbus/`**. Em particular, `calcular_acessos` de `nimbus/estado.py` não pode ser reutilizado: a solução reimplementa a regra.
- O diretório só pode ser lido pelo MCP (ferramentas `listar_times`, `consultar_time`, `listar_cargos`, `consultar_colaborador`).
- Comportamento dos sistemas (lido em `nimbus/sistemas.py`): toda escrita leva cerca de 800 ms; `indisponivel` devolve 503 sem efeito; `grava_e_falha` aplica o efeito e devolve 504; leituras (GET) nunca falham e não contam como falha consumida.
- Google ADK fixado em versão exata da série 2. A API inspecionada (2.16.0, a mais recente em 2026-12-07) oferece `google.adk.workflow.{Workflow, JoinNode, RetryConfig, node, START}`, `google.adk.events.RequestInput`, `SqliteSessionService`, `BasePlugin`, e retomada de pausa via `FunctionResponse(name="adk_request_input", id=<interrupt_id>)` enviada a `runner.run_async(..., invocation_id=...)`. Um nó com `rerun_on_resume=False` (padrão) termina usando a resposta humana como saída.

## Goals / Non-Goals

**Goals:**
- Cada garantia mora em código determinístico e localizável (para a seção Garantias do README), nunca na decisão do modelo.
- Uma única chamada ao modelo por interpretação, para caber na cota do Gemini (o fluxo do avaliador faz "algumas dezenas").
- Toda escrita nos sistemas é segura para repetir antes de ser repetida.

**Non-Goals:**
- Concorrência entre pedidos, reinício no meio do provisionamento, readmissão e mudança de time (fora de escopo no enunciado).
- Testes automatizados e evals (fora de escopo; a validação é pelo fluxo do avaliador, roteirizado em script de verificação manual).

## Decisions

### D1. Layout do código
Pacote `esteira/` na raiz, ao lado de `nimbus/`:

```
esteira/
  __init__.py, __main__.py      # python -m esteira → uvicorn na porta 8000
  config.py                     # .env, URLs, modelo, caminhos (var/esteira.db)
  modelos.py                    # Pydantic: PedidoExtraido, Pedido, Pendencia, Acesso, respostas
  politica.py                   # calcular_acessos / universo_revogacao (Garantia 1)
  email.py                      # derivar_email (regra do e-mail)
  diretorio.py                  # cliente MCP (mcp.ClientSession sobre streamable-http)
  agente.py                     # LlmAgent intérprete com output_schema
  sistemas/                     # clientes HTTP idempotentes + retentativa (Garantias 3 e 5)
    _http.py, email.py, github.py, chat.py, nuvem.py
  workflow.py                   # grafo ADK (Garantias 2 e 4)
  auditoria.py                  # repositório da trilha + plugin ADK
  repositorio.py                # SQLite: pedidos, pendências, trilha
  servico.py                    # Runner/App: abrir, responder, retomar pedidos
  api.py                        # FastAPI, contrato do enunciado
```
Comando da API: `uv run python -m esteira`. Alternativa descartada: script `[project.scripts]`, que exigiria mudar o `module-name` do `uv_build` (hoje só empacota `nimbus`). `python -m` funciona porque `uv run` roda da raiz e o diretório atual entra no `sys.path`.

### D2. Agente intérprete: uma chamada, sem ferramentas, catálogo vindo do MCP
`LlmAgent` com `output_schema=PedidoExtraido` (`tipo`, `pessoa`, `time`, `cargo`, `nivel`, todos opcionais exceto `tipo`, com `time`/`cargo`/`nivel` restritos aos ids do diretório ou `null`). Antes do agente, um nó de código busca `listar_times` e `listar_cargos` **pelo MCP** e injeta os ids e nomes na instrução por meio de state. O agente recebe o texto original mais as perguntas e respostas anteriores do RH.

- *Por quê*: a dica do enunciado alerta que modelos menores devolvem resposta vazia depois de chamar ferramenta e trocam cargo por nível. Sem ferramenta, há uma chamada só ao modelo, a saída é validada por schema e o mapeamento nome→id usa ids reais.
- *Alternativa*: dar `McpToolset` ao agente. Funciona, mas multiplica chamadas ao modelo e falha de forma não determinística. A conferência continua passando pelo MCP, como o enunciado exige.
- Instrução explícita: "não invente; deixe `null` o que o texto não disser". Um time citado que não está no catálogo (ex.: "Jurídico") é devolvido em `time_citado` (texto livre), para a pergunta citar o nome errado.

### D3. Conferência no diretório em código, via MCP
Nó `validar` (código) chama `consultar_time`, a lista de `listar_cargos` (cargos e níveis) e, no desligamento, `consultar_colaborador`. Gera a lista de problemas: campo ausente, ou valor inexistente. Se houver problema, roteia para `perguntar_rh`; senão segue. O e-mail é derivado em código (`email.py`: NFKD, remove diacríticos, minúsculas, primeiro e último token). No desligamento, o e-mail usado é o devolvido pelo diretório.

### D4. Grafo do workflow

```
START → preparar_catalogo → interpretar(agente) → registrar_extracao → validar
validar ──(incompleto)──▶ perguntar_rh [RequestInput dado_faltante] → interpretar   (laço)
validar ──(admissao)────▶ calcular_politica ─┬▶ prov_email ─┐
                                             ├▶ prov_github ┤
                                             ├▶ prov_chat ──┤
                                             ├▶ prov_nuvem ─┼▶ juntar(JoinNode) → concluir
                                             └▶ sensiveis ──┘
                          sensiveis = pedir_aprovacao [RequestInput aprovacao] → prov_sensiveis
validar ──(desligamento)▶ calcular_revogacao ─┬▶ rev_email ─┐
                                              ├▶ rev_github ┤
                                              ├▶ rev_chat ──┼▶ juntar → concluir
                                              └▶ rev_nuvem ─┘
```

- Roteamento por saída de nó (rota `incompleto` / `admissao` / `desligamento`).
- **Paralelismo (Garantia 4)**: os quatro ramos de sistema saem do mesmo nó e convergem num `JoinNode`, que espera todos os predecessores. Dentro de cada ramo, os itens (canais, papéis, times) também rodam com `asyncio.gather`, o que gera sobreposição no registro mesmo dentro de um sistema.
- **Aprovação (Garantia 2)**: o ramo `sensiveis` é irmão dos quatro ramos. Se não há sensíveis, ele termina na hora sem pausar. Se há, ele emite `RequestInput` com payload `{tipo: "aprovacao", gestor, acessos_sensiveis}`. Como uma pausa só suspende o próprio ramo, os irmãos rodam até o fim, e `runner.run_async` só retorna depois disso. Com isso, quando a API devolve a pendência, os não sensíveis já estão criados. Na retomada, o nó de pausa termina com a resposta como saída (`rerun_on_resume=False`), `prov_sensiveis` cria (se `aprovado`) ou registra a recusa, e o `JoinNode` fecha.
- Os sensíveis são criados pelos mesmos clientes idempotentes da D6.
- A saída de cada nó de provisionamento é a lista de acessos efetivados, e `concluir` monta `acessos.criados` / `revogados`.
- **Ponto a validar no spike (tarefa 2.x)**: o `JoinNode` mantém a saída dos ramos já concluídos depois da retomada numa nova invocação. Se não mantiver, os resultados ficam persistidos no repositório do pedido (D8), que é a fonte de `acessos`. Essa é a opção preferida de qualquer forma.

### D5. Retentativa
Cada operação unitária (ex.: "pôr `carla` no canal `risco`") roda num laço `executar_com_retentativa` em `sistemas/_http.py`. O laço repete em 5xx, timeout e erro de conexão, com backoff exponencial de 0,5 s até 8 s com jitter e até 10 tentativas. 4xx semânticos (409, 404) são resultados, não erros. Cada tentativa vai para a trilha.
- *Por que não só o `RetryConfig` do nó*: repetir o nó inteiro refaz todos os itens do ramo e esconde qual tentativa falhou. O `RetryConfig(max_attempts=3)` fica nos nós de sistema como rede externa, o que é seguro porque toda operação é idempotente (D6). Essa composição vai documentada no README.
- Timeout do httpx de 30 s (bem acima dos 800 ms). Um timeout curto poderia abandonar uma escrita ainda em curso e levar a duplicar a nuvem.

### D6. Idempotência por sistema (Garantia 3)
| Sistema | Criar | Revogar |
|---|---|---|
| E-mail | `POST /email/contas`; 201 ou **409 = sucesso** (um 504 depois de gravar vira 409 na tentativa seguinte, com efeito `ja_existia`, não `duplicado`) | `DELETE`; 204 ou **404 = sucesso** |
| GitHub | `PUT .../membros/{email}`: idempotente por natureza | `DELETE`: sempre 204 |
| Chat | `POST` com `Idempotency-Key = sha256(pedido_id:canal:email)`, **igual em todas as tentativas**; a repetição devolve 200 com o registro anterior | `DELETE /chat/canais/{canal}/membros/{email}` (remove todos os registros daquele e-mail) |
| Nuvem | **Antes de cada tentativa**, `GET /nuvem/papeis?email=`: se o papel já existe, para sem POST. O GET nunca falha e não consome falha, então o 504 de `grava_e_falha` é detectado sem duplicar | `GET` por e-mail → `DELETE /nuvem/papeis/{id}` de cada atribuição **da pessoa**; 404 = sucesso; repete o GET até a lista vir vazia |

Os papéis da mesma pessoa na nuvem rodam em paralelo entre si, mas cada papel tem uma única tarefa, então nunca há dois POSTs concorrentes para o mesmo `(email, papel)`.

### D7. Desligamento (Garantia 5)
`calcular_revogacao` usa `politica.universo_revogacao()`: todos os `times_github` e `canais` de todos os blocos (inclusive `sensiveis`). Cada ramo lista (GET) e remove só onde a pessoa aparece, e depois confere com novo GET. Toda remoção é endereçada pelo e-mail da pessoa, ou por ids filtrados pelo e-mail dela, então terceiros nunca são tocados. Sem aprovação no desligamento: revogar sensível não exige gestor.

### D8. Persistência e retomada após reinício

Spike executado com ADK 2.16.0 (`uv run python scripts/spike_workflow.py`):
os quatro ramos de 0,8 s terminaram em 0,92 s antes da devolução da pausa.
Um segundo processo retomou o mesmo `invocation_id` e completou a junção,
preservando as quatro saídas sem reexecutar os ramos. O plano B de executar
sensíveis fora do grafo não foi necessário e não deve ser utilizado.

Detalhes confirmados da API real:
`SqliteSessionService` exige importação de
`google.adk.sessions.sqlite_session_service` (não é exportado por `sessions`).
`RequestInput` vira uma chamada `adk_request_input` em `Event.content`;
o identificador está em `FunctionCall.id`. Não existe `Event.request_input`.
Nos nós de código, `author` identifica o workflow; a identidade do nó fica em
`node_info.path`. A junção devolve um dicionário indexado pelos nomes dos
predecessores. A retomada usa a mesma invocação e `FunctionResponse`.
- `SqliteSessionService` (`var/sessoes-adk.db`) guarda as sessões e eventos do ADK.
- Tabelas próprias em `var/esteira.db`:
  - `pedidos`: `pedido_id`, `session_id`, `invocation_id`, `situacao`, `pedido_json`, `acessos_json`;
  - `pendencias`: `id` = `interrupt_id`, `pedido_id`, `tipo`, `mensagem`, `payload_json`, `aberta`;
  - `trilha`: `seq`, `pedido_id`, `horario`, `etapa`, `detalhe_json`.
- Motivo da separação, confirmado no grupo 6: a escrita síncrona da trilha
  no mesmo arquivo pode bloquear o event loop esperando a transação do
  `aiosqlite` do ADK, que por sua vez precisa desse event loop para terminar
  (`sqlite3.OperationalError: database is locked`). Arquivos separados evitam
  esse ciclo sem descartar eventos nem enfraquecer a persistência. Reinício
  no meio de escritas continua fora de escopo, como no enunciado.
- `pedido_id` = `session_id` (uuid4). `pendencia.id` = `interrupt_id` do `RequestInput`.
- Responder: `servico.responder` busca a pendência **aberta** com aquele id. Se não achar, devolve 409 antes de tocar no runner. Se achar, marca como fechada e chama `runner.run_async(user_id, session_id, invocation_id, new_message=Content(parts=[FunctionResponse(id=interrupt_id, name="adk_request_input", response=...)]))`. Por isso, a segunda resposta idêntica recebe 409 sem nenhuma chamada nova aos sistemas.
- Após cada execução, `servico` varre os eventos devolvidos: se há `RequestInput` pendente, grava a pendência e `situacao=aguardando_resposta`; se o fluxo terminou, `concluido`; se houve exceção, `falhou`.
- Um lock global (`asyncio.Lock`) serializa as execuções, já que o avaliador abre um pedido por vez.

### D9. Trilha (requisito 7)
Duas fontes gravam no mesmo repositório:
1. **Plugin ADK** (`AuditoriaPlugin(BasePlugin)`, registrado no `App`): `on_user_message_callback` grava o texto e as respostas recebidas, e `on_event_callback` grava eventos de `RequestInput` (perguntas e pedido de aprovação), saídas de nó e erros.
2. **Código explícito**: `registrar_extracao` grava o pedido estruturado, já que a dica do enunciado avisa que a saída do agente não chega ao plugin como saída de nó. `calcular_politica` grava a lista, `prov_sensiveis` grava a decisão do gestor, e cada tentativa HTTP grava `{sistema, operacao, recurso, tentativa, status, resultado}`.

Itens: `{"horario": ISO-8601, "etapa": str, "detalhe": obj}`, ordenados por `seq`.

### D10. API
FastAPI em `esteira/api.py`, com rotas e códigos exatamente como em `specs/api-de-pedidos`. O objeto de pedido é sempre `{pedido_id, situacao, pendencia, pedido, acessos}`. Na pendência de aprovação, os campos extras são `gestor: {nome, email}` e `acessos_sensiveis: [...]`. Os itens de `criados` e `revogados` têm a forma `{"sistema": "chat", "recurso": "risco"}`. O `pedido` exposto usa `pessoa` = nome.

### D11. Modelo Gemini e configuração

Atualização comprovada na implementação: usar `gemini-3.5-flash-lite` como
padrão. O endpoint devolveu 404 para o 2.5 Flash ("no longer available to
new users") e recomendou esse substituto, que passou nos seis textos reais.
A chave local foi preservada; apenas `ESTEIRA_MODELO` mudou.
O schema local continua rejeitando extras, mas seu JSON Schema omite
`additionalProperties`, rejeitado pelo endpoint 2.5 com HTTP 400.
`.env`: `GOOGLE_API_KEY`, `GOOGLE_GENAI_USE_VERTEXAI=FALSE`, `ESTEIRA_MODELO` (padrão `gemini-2.5-flash`), `NIMBUS_SISTEMAS_URL` (padrão `http://localhost:8100`), `NIMBUS_DIRETORIO_URL` (padrão `http://localhost:8765/mcp`). Trocar de modelo por variável permite desenvolver com um modelo e validar com outro, como sugerem as Dicas finais. A versão do ADK é fixada como `google-adk==2.16.0`, salvo se o spike encontrar algo que obrigue a outra versão 2.x ≥ 2.2.0.

### D12. AGENTS.md / CLAUDE.md
`AGENTS.md` traz as regras do projeto (pastas intocáveis, sem importar `nimbus/`, MCP obrigatório, contrato da API, garantias). `CLAUDE.md` é um link simbólico para `AGENTS.md`, versionado como symlink (`git config core.symlinks true`).

## Risks / Trade-offs

- [O `JoinNode` ou o `RequestInput` se comportam diferente do lido no código-fonte ao retomar em nova invocação ou depois de reinício] → Spike na fase 2 antes de construir tudo. O plano B é manter a fonte da verdade de `acessos` e pendências no SQLite próprio (já previsto), e se a retomada do ramo falhar, executar `prov_sensiveis` diretamente no serviço com os mesmos clientes idempotentes. Esse limite vai documentado no README, como o enunciado pede.
- [Cota e latência do Gemini] → Uma chamada por interpretação, modelo configurável e retentativa em 429/503 do modelo (config `HttpRetryOptions` do `google-genai`).
- [Modelo troca cargo por nível ou mapeia time errado] → `output_schema` com enums dos ids, mais conferência em código pelo MCP. Valor fora do diretório vira pergunta, nunca chute.
- [Timeout do cliente abandona escrita em andamento e duplica a nuvem] → timeout de 30 s, e GET antes de cada tentativa.
- [Lock global serializa pedidos] → aceitável: concorrência está fora de escopo.
- [Symlink no Windows exige privilégio ou modo desenvolvedor] → criar com `git config core.symlinks true`. Se o SO não permitir, o Git ainda versiona o link (modo 120000) e no clone em Linux/macOS ele é materializado.

## Migration Plan

Projeto novo: sem migração. Rollback = reverter os commits; `var/` é descartável.
