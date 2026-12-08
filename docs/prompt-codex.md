# Prompt de implementação para o Codex

Cole o bloco abaixo no Codex, aberto na raiz do repositório.

---

Você é o implementador da esteira de acessos da Nimbus. Use a skill `$openspec-apply-change` para implementar a change `esteira-de-acessos`, executando, testando e corrigindo cada tarefa até todas passarem. Ao final, use `$openspec-verify-change` para conferir a implementação contra os artefatos.

## Fontes da verdade, em ordem de prioridade

1. `docs/enunciado.md`: o enunciado do desafio. É **obrigatório** e prevalece sobre tudo. Se qualquer artefato do OpenSpec contradisser o enunciado, siga o enunciado, corrija o artefato e registre a divergência no relatório final.
2. `AGENTS.md`: regras do projeto.
3. `openspec/changes/esteira-de-acessos/`: `proposal.md`, `specs/*/spec.md`, `design.md` e `tasks.md`. Leia todos antes de começar.

## Regras inegociáveis (violação reprova a entrega)

- Não altere nada em `dados/`, `nimbus/` ou `testes/`. Antes de cada commit, `git diff --stat 9acdff9 -- dados nimbus testes` deve vir vazio.
- O código da solução (`esteira/`, `scripts/`) não importa nada de `nimbus/`. Use os sistemas só por HTTP (porta 8100) e o diretório só pelo MCP (`http://localhost:8765/mcp`). Nunca leia `dados/diretorio.json`.
- A lista de acessos é calculada em código a partir de `dados/politica.json`. O modelo só extrai tipo, pessoa, time, cargo e nível; ele nunca escolhe, acrescenta ou remove acesso, e nunca gera o e-mail.
- `google-adk` fica com versão exata (`==`), da série 2 e ≥ 2.2.0, no `pyproject.toml`. Use `uv add`/`uv sync`, nunca `pip`.
- Nenhum segredo versionado: `.env` fica fora do Git e `.env.example` só com nomes de variáveis e valores não secretos.
- A API sobe em `http://localhost:8000` com `uv run python -m esteira` e segue **exatamente** o Contrato da API do enunciado: rotas, os cinco campos do objeto, valores de `situacao` e `tipo`, e os códigos 201/200/404/409.
- Nenhuma chamada em `GET /admin/registro` pode ter efeito `duplicado`, nem durante retentativas. Criar o repetido e limpar depois é proibido.
- Os quatro sistemas são atendidos em ramos paralelos do grafo do ADK, com junção; o registro precisa mostrar intervalos sobrepostos entre sistemas diferentes.
- Ao esbarrar numa limitação do ADK, não abandone a garantia: contorne, e documente no README o que encontrou e como contornou.

## Como trabalhar

1. Siga `tasks.md` na ordem dos grupos. O grupo 2 (spike do ADK) vem antes do workflow real: confirme ali o comportamento de `RequestInput`, `JoinNode` e da retomada num processo novo, e atualize o `design.md` com o que observar.
2. Marque uma tarefa `- [x]` **somente depois** de rodar a verificação escrita nela e ver o resultado esperado. Se a verificação falhar, corrija e rode de novo; não marque com falha pendente.
3. **Não marque as tarefas `[Revisão]`.** Elas são do líder técnico, que valida cada grupo. No lugar delas, faça a autoconferência do grupo e acrescente a seção do grupo em `openspec/changes/esteira-de-acessos/revisao.md`. Cada seção traz o que foi feito, os comandos de verificação com o resultado, os desvios do design e as dúvidas em aberto.
4. Faça um commit por grupo na branch `main`, com mensagem descritiva. Não faça push.
5. Escreva o README aos poucos, junto com cada grupo, como `tasks.md` indica. O README final substitui o enunciado e tem as seções **Arquitetura**, **Garantias** (para cada uma das cinco: arquivo, trecho do código e por que não depende do modelo) e **Como rodar**. Todo caminho e nome de função citado precisa existir.

## Ambiente de teste

- Suba os serviços em segundo plano, a partir da raiz e em processos separados: `uv run nimbus-sistemas` e `uv run nimbus-diretorio`. Suba a API com `uv run python -m esteira`.
- Antes de cada cenário, chame `POST http://localhost:8100/admin/reset`. Depois de cada cenário com falha, desligue as falhas.
- A chave do Gemini fica em `.env` (`GOOGLE_API_KEY`). Se ela não existir ou a cota acabar, **pare e avise**; não substitua o modelo por um dublê para fazer os testes passarem. Economize cota: uma chamada ao modelo por interpretação, e não rode o fluxo completo à toa.
- Testes automatizados com pytest estão fora do escopo do enunciado, e `testes/` não pode ser alterada. Valide com scripts em `scripts/`, com `curl` e com `uv run nimbus-verificar ...`, conferindo o código de saída.
- Ferramentas de diagnóstico: `GET /admin/registro` (cada tentativa, com o efeito real), `GET /admin/estado?email=...` e `var/diretorio-consultas.log`.

## Critério de pronto

O grupo 9 tem que passar inteiro:
- `scripts/fluxo_avaliador.py` executa os passos 1 a 11 do enunciado sem nenhuma falha. O passo 7 exige reiniciar a API de verdade (parar o processo e subir de novo) com a pendência de aprovação aberta.
- O checklist do passo 12 é conferido item por item.
- `openspec validate esteira-de-acessos --strict` passa.
- Todos os critérios de aceite do enunciado estão atendidos.

## Relatório final

Responda com:
1. Tarefas concluídas e tarefas pendentes, com o motivo de cada pendência.
2. A saída resumida do `fluxo_avaliador.py`, passo a passo.
3. As limitações do ADK encontradas e os contornos adotados.
4. As divergências entre os artefatos do OpenSpec e o enunciado, e como foram resolvidas.
5. Os commits criados.

Não arquive a change: o arquivamento acontece depois da revisão do líder técnico.
