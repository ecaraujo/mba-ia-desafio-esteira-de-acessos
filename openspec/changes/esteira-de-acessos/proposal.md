# Proposal

## Why

Na Nimbus, admissões e desligamentos são feitos à mão nos quatro sistemas (e-mail, GitHub, chat, nuvem), o que gera esforço repetido e, no desligamento, ex-funcionários com acesso ativo. O desafio (docs/enunciado.md) pede uma esteira com Google ADK em que um pedido do RH em texto livre vira **exatamente** os acessos da política, criados **uma única vez**, com aprovação do gestor para o que é sensível. O repositório base traz só o "mundo" (dados, sistemas simulados, diretório MCP, verificador); agente, workflow e API são a entrega.

## What Changes

- Novo pacote Python da solução (fora de `nimbus/`, sem importar nada dele) com:
  - **Agente intérprete** (Gemini via Google ADK) que transforma o texto do RH num pedido estruturado com output schema, consultando o diretório **somente pelo servidor MCP** em `http://localhost:8765/mcp`.
  - **Workflow ADK 2** (grafo) com nós de código: validação no diretório, pergunta ao RH via `RequestInput` quando falta dado ou o dado não existe, cálculo da política em código a partir de `dados/politica.json`, provisionamento/revogação nos quatro sistemas **em paralelo** com junção, e espera da aprovação do gestor para acessos sensíveis em ramo próprio.
  - **Clientes idempotentes** por sistema, com retentativa: 409 do e-mail como sucesso, PUT idempotente do GitHub, `Idempotency-Key` determinística no chat, e na nuvem consulta antes de cada tentativa (GET por e-mail) para nunca duplicar após `grava_e_falha`.
  - **Trilha de auditoria** persistente por pedido (pedido estruturado, perguntas e respostas do RH, decisão do gestor, cada chamada aos sistemas com resultado), alimentada por plugin/hook e por nós de código.
  - **API FastAPI** em `http://localhost:8000` com o contrato exato: `POST /pedidos`, `POST /pedidos/{id}/respostas`, `GET /pedidos/{id}`, `GET /pedidos/{id}/trilha`; sessões ADK persistidas em SQLite para sobreviver ao reinício enquanto o pedido espera resposta humana.
- `pyproject.toml`: novas dependências, com `google-adk` em versão **exata** da série 2 (>= 2.2.0). A API inicia por `uv run python -m esteira`, sem novo entry point.
- `.env.example` versionado (sem segredos); `.env` continua ignorado.
- `README.md` na raiz substituído pelas seções **Arquitetura**, **Garantias** e **Como rodar**.
- `AGENTS.md` com as regras do projeto para agentes de código, e `CLAUDE.md` como link simbólico para ele.
- Sem mudanças em `dados/`, `nimbus/` e `testes/`.

## Capabilities

### New Capabilities
- `interpretacao-de-pedidos`: extração do pedido estruturado a partir do texto do RH, conferência no diretório via MCP, geração do e-mail e perguntas ao RH quando falta dado ou ele não existe.
- `politica-de-acessos`: cálculo determinístico, em código, da lista de acessos (todos + por_time + por_nivel) e da separação entre sensíveis e não sensíveis.
- `aprovacao-de-sensiveis`: pendência de aprovação dirigida ao gestor do time, sem bloquear os não sensíveis, com aprovação/recusa pela API e sobrevivência a reinício.
- `provisionamento-de-acessos`: criação e revogação nos quatro sistemas em paralelo, com retentativa e idempotência que garantem efeito único mesmo com falhas, incluindo desligamento sem sobra e sem afetar terceiros.
- `trilha-de-auditoria`: registro persistente e consultável de tudo que aconteceu em cada pedido.
- `api-de-pedidos`: contrato HTTP de abertura, resposta, consulta e trilha de pedidos, com códigos de status definidos.

### Modified Capabilities
(nenhuma: não há specs existentes)

## Impact

- **Código novo**: pacote da solução (ex.: `esteira/`), sem tocar em `dados/`, `nimbus/`, `testes/`.
- **Dependências**: `google-adk==<versão exata 2.x>`, `python-dotenv`; `fastapi`, `uvicorn`, `httpx`, `mcp` já existem.
- **Serviços externos**: Gemini (Google AI Studio, chave em `GOOGLE_API_KEY`), sistemas simulados em `:8100`, diretório MCP em `:8765/mcp`.
- **Estado local**: banco SQLite em `var/` (já ignorado no Git) para sessões ADK, pedidos e trilha.
- **Documentação**: README reescrito; `docs/enunciado.md` preserva o enunciado original.
