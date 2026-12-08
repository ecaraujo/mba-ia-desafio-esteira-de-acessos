# AGENTS.md

Instruções compartilhadas por todos os agentes de código deste repositório (Claude Code lê pelo `CLAUDE.md`, que é um link simbólico para este arquivo; Codex lê este arquivo diretamente).

## O projeto

Esteira de acessos da Nimbus com Google ADK. A especificação completa está em `docs/enunciado.md` e é a fonte da verdade. As specs vigentes estão em `openspec/specs/`. A change que implementou a esteira (proposal, design, tasks, revisão) está arquivada em `openspec/changes/archive/2026-12-07-esteira-de-acessos/`. Mudanças novas entram como uma nova change do OpenSpec.

A filosofia: **o modelo lê o pedido, a política decide o acesso e o código garante que ele aconteça uma vez só.**

## Regras inegociáveis

1. **Não alterar** `dados/`, `nimbus/` nem `testes/`. Devem ficar idênticas ao commit base `9acdff9`.
2. **Não importar nada de `nimbus/`** no código da solução (`esteira/`). Aquele pacote é o mundo externo.
3. O diretório da empresa é consultado **somente pelo servidor MCP** (`http://localhost:8765/mcp`). Nunca ler `dados/diretorio.json`.
4. A lista de acessos sai de `dados/politica.json`, **calculada em código**. O modelo nunca escolhe, acrescenta ou remove acesso.
5. Nenhuma chave de API versionada. `.env` fica fora do Git; `.env.example` lista as variáveis sem segredo.
6. `google-adk` fixado em versão exata da série 2 (≥ 2.2.0).
7. A API em `http://localhost:8000` segue **exatamente** o contrato do enunciado (rotas, campos, códigos 201/200/404/409).
8. Nenhuma chamada aos sistemas pode ter efeito `duplicado` no `GET /admin/registro`. Criar o repetido e limpar depois não vale.
9. Se esbarrar numa limitação do ADK, documentar no README o que encontrou e como contornou, sem abandonar a garantia.

## As cinco garantias

1. Quem decide acesso é a política (código, a partir de `dados/politica.json`).
2. Nada sensível sem o gestor (`RequestInput`, retomada pela API, sobrevive a reinício).
3. Cada acesso acontece uma vez só (idempotência por sistema e retentativa).
4. Os quatro sistemas em paralelo (ramos paralelos e junção no grafo).
5. Desligamento não deixa sobra e não toca em terceiros.

## Como rodar os serviços do mundo externo

```
uv sync
uv run nimbus-sistemas     # http://localhost:8100
uv run nimbus-diretorio    # http://localhost:8765/mcp
```
Cada um num terminal separado, a partir da raiz do projeto.

## Papéis

- **Implementador**: executa as tarefas do `tasks.md` da change ativa em ordem, marcando cada uma só depois de rodar a verificação descrita nela.
- **Líder técnico / revisor**: valida cada grupo no checkpoint **[Revisão]** contra `docs/enunciado.md`, as specs e o design, antes de liberar o próximo grupo. Reprova qualquer violação das regras acima.

## Convenções

- Python 3.12+, projeto gerenciado com `uv`. Código, nomes e mensagens em português, como o restante do repositório.
- Commits pequenos, um por tarefa ou grupo, com mensagem descritiva.
