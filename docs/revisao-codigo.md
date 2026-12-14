# Revisão de código contra o enunciado

Data: 2026-12-13. Base revisada: `b857ba8` (main).
Referência: [docs/enunciado.md](enunciado.md), [AGENTS.md](../AGENTS.md).

Revisão estática do código. Não rodei o fluxo do avaliador, porque ele consome cota do Gemini e reinicia os serviços. Rode `scripts/fluxo_avaliador.py` depois das correções.

**Como usar este documento (agente desenvolvedor):** conforme o `AGENTS.md`, abra uma nova change do OpenSpec, por exemplo `corrigir-achados-da-revisao`, com uma tarefa por achado. Corrija na ordem de severidade. Cada achado traz o critério de aceite que a tarefa deve verificar. Não altere `dados/`, `nimbus/` nem `testes/`.

## Terceira reavaliação, com o fluxo completo no Gemini real (2026-12-13, base `ed34b1c`)

**Veredito: N3 resolvido. O fluxo completo passou de novo, passos 1 a 11, sem nenhuma falha da aplicação. Não há achado aberto.**

**O que mudou (`683191c`, `ee718aa`, `ed34b1c`):**
- `esteira/api.py` ganhou a classe `RotaDePedidoPublicado`. As rotas `GET /pedidos/{id}/trilha` e `POST /pedidos/{id}/respostas` chamam `Servico.consultar` antes do handler. Por isso aplicam a mesma regra de publicação do `GET /pedidos/{id}`: 404 durante a abertura, e 404 para ID inexistente antes de decodificar o corpo.
- O handler customizado de `RequestValidationError` foi removido. Bytes inválidos num pedido publicado agora retornam 400, e num pedido inexistente retornam 404. O enunciado exige apenas o 404 para pedido inexistente, e isso está atendido.
- Spec `api-de-pedidos` com o novo requisito. Change arquivada em `2026-12-14-alinhar-visibilidade-dos-pedidos`. README atualizado.

**Verificações:**
- `scripts/testar_achados_revisao.py`: exit 0, com as novas asserções de trilha 404/200 e bytes inválidos.
  - Observação para o ambiente: no sandbox, o script só rodou com `TMP` apontando para uma pasta gravável. Isso porque o `TemporaryDirectory` usa a pasta temporária do sistema. Não é defeito do código.
- `openspec validate --specs --strict`: 6/6.
- `dados/`, `nimbus/`, `testes/` idênticos a `9acdff9`. Nenhum import de `nimbus`, nenhuma leitura de `diretorio.json`, nenhum `.env` ou `.db` versionado.

**Fluxo com Gemini real.** Usei o mesmo roteiro independente da rodada anterior: textos exatos, reset só no passo 1 e API derrubada e subida de novo no passo 7.

| Passo | Resultado |
|---|---|
| 2 | Carla concluída. Verificador 0. Escritas sobrepostas entre sistemas. **N3:** o pedido da Carla foi consultado durante a abertura, quando a trilha interna já tinha 1, 2, 3, 6 e 14 eventos. Nesse período, `GET /pedidos/{id}` e `GET /pedidos/{id}/trilha` devolveram **404** em todas as consultas. Após o POST, a trilha devolveu 200 com os 15 eventos desde o início. A única consulta 200/200 durante a espera viu os 15 eventos finais, já publicados antes de a resposta HTTP chegar ao cliente, o que está correto. |
| 3–4 | Rodrigo: `dado_faltante`, estado vazio. "Jurídico" gera nova pendência sem escrita, e "Dados" conclui. Verificador 0. |
| 5–6 | Beatriz: `aprovacao` com Sofia Arantes. Sensíveis ausentes. A recusa conclui. `--sem-sensiveis` 0. |
| 7 | Após o reinício, o GET é idêntico. A aprovação gera só `github infraestrutura` e `nuvem deploy-producao`. Verificador 0. O reenvio recebe 409, sem chamada, sem mudança de estado e sem mudança no pedido. |
| 8 | Chat 503 ×3 e nuvem 504 confirmados. Renata concluída. Verificador 0. Um registro por canal e um por papel. |
| 9–10 | Marcos e Priscila desligados (`--desligado` 0). Priscila ficou intacta no passo 9. Os 2 erros 503 do e-mail foram confirmados. Depois do passo 10, os verificadores de Carla, Rodrigo, Tiago e Renata continuam em 0. |
| 11 | A trilha do Tiago tem `pedido_estruturado`, 1 `decisao_gestor` e 14 `chamada_sistema` com status e resultado. A do Rodrigo tem `pergunta_humana` e `resposta_rh`. O `diretorio-consultas.log` está preenchido. A trilha de um pedido inexistente devolve 404. |

O registro teve 131 chamadas, nenhuma `duplicado`. Os logs da API, antes e depois do reinício, não têm erros.

**Pendente:** nada para o desenvolvedor. Continua valendo a recomendação de validar com uma cota de modelo separada da usada no desenvolvimento.

## Segunda reavaliação, com o fluxo completo no Gemini real (2026-12-13, base `e0417e4`)

**Veredito: o fluxo completo do enunciado passou, 11 de 11 passos, sem nenhuma falha.**

**O que mudou desde a reavaliação anterior (`e0417e4`):**
- `GET /pedidos/{id}` não espera mais o lock. Durante uma resposta em andamento, ele devolve na hora a última versão publicada, via `Servico._preservar_resposta`. Durante a abertura, devolve 404. Isso resolve o N2.
- O README e a docstring de `testar_achados_revisao.py` agora descrevem os serviços compartilhados e o reset. Isso resolve o N1.

**Como testei.** O roteiro é independente dos scripts do desenvolvedor e foi montado a partir do enunciado:
- textos exatos do enunciado, com acentos (o `scripts/fluxo_avaliador.py` usa textos sem acento);
- `POST /admin/reset` só no passo 1, como faz o avaliador, para que os admitidos se acumulem até o passo 11 (o script do desenvolvedor dá reset entre os passos, o que é menos rigoroso);
- `uv run nimbus-verificar` pela linha de comando;
- API subida com `uv run python -m esteira`;
- no passo 7, o processo da API foi derrubado à força (com a porta 8000 conferida livre) e subido de novo;
- modelo `gemini-3.5-flash-lite`.

| Passo | Resultado |
|---|---|
| 1 | Marcos com os acessos iniciais. |
| 2 | Carla `concluido` em 18 s, sem pendência, com pedido estruturado correto. Verificador 0. Escritas de e-mail e chat no mesmo intervalo (início 00:19:25.300 nos dois). |
| 3 | Rodrigo em `aguardando_resposta` com `dado_faltante`. Estado vazio. O `GET` devolve o mesmo objeto do `POST`. |
| 4 | "É do time Jurídico" gera nova pendência ("Jurídico nao existe no diretorio"), sem nenhuma escrita no registro. "É do time de Dados" conclui. Verificador 0. |
| 5 | Pendência `aprovacao` com o gestor `Sofia Arantes` e os dois sensíveis. `infraestrutura` e `deploy-producao` ausentes. Verificador `--sem-sensiveis` 0. |
| 6 | A recusa conclui. Verificador `--sem-sensiveis` 0. |
| 7 | Depois do reinício, o `GET` é idêntico ao anterior e a trilha foi preservada. A aprovação conclui e gera só duas escritas (`github infraestrutura`, `nuvem deploy-producao`). Verificador 0. O reenvio recebe 409, sem nova chamada e sem mudança no pedido. |
| 8 | Com 3 respostas 503 do chat e um 504 da nuvem (confirmados no registro), Renata conclui. Verificador 0. Um registro por canal e uma atribuição por papel. |
| 9 | Marcos desligado. Verificador `--desligado` 0. Priscila e os cinco admitidos intactos. |
| 10 | Com 2 respostas 503 do e-mail (confirmadas), Priscila desligada. Verificador `--desligado` 0. Demais pessoas intactas. |
| 11 | A trilha do Tiago tem `pedido_estruturado`, `decisao_gestor` (`aprovado: true`) e 14 itens `chamada_sistema`, cada um com status e resultado. A trilha do Rodrigo tem cada `pergunta_humana` e `resposta_rh`. `var/diretorio-consultas.log` está preenchido. |

**Conferências adicionais:**
- 131 chamadas no registro ao fim, nenhuma com efeito `duplicado`. Conferido depois de cada passo, não só no fim.
- Nenhum `Traceback` ou erro nos logs dos dois processos da API.

**Achado novo, de severidade baixa e sem bloquear a entrega:**

- **N3.** Durante o primeiro `POST`, o `GET /pedidos/{id}` devolve 404, mas o `GET /pedidos/{id}/trilha` do mesmo id devolve 200 com itens.
  - Na prática não tem efeito, porque o cliente só conhece o id depois que o `POST` volta.
  - Opcional: aplicar a mesma regra do `Servico.consultar` à rota da trilha, ou documentar a diferença.

**Pendências para a entrega:**
- Fazer commit deste documento, ou removê-lo, conforme a preferência.
- Na correção oficial, usar um projeto ou modelo com cota separada. Esta rodada usou cerca de 10 chamadas ao modelo.

## Reavaliação (2026-12-13, base `cb29bbc`)

As correções entraram na change `2026-12-13-corrigir-achados-da-revisao`, já arquivada. Os dez achados abaixo foram resolvidos.

**Verificações feitas nesta reavaliação:**
- `uv run python scripts/testar_achados_revisao.py`, com os serviços Nimbus no ar e o Gemini simulado: código 0.
- `openspec validate --specs --strict`: 6 de 6 specs válidas.
- `git diff --stat 9acdff9 HEAD -- dados nimbus testes`: vazio.
- Nenhum import de `nimbus` e nenhuma leitura de `diretorio.json` em `esteira/` ou `scripts/`.

| # | Situação | Como foi resolvido |
|---|---|---|
| A1 | Resolvido | `HttpRetryOptions(attempts=6, initial_delay=4, max_delay=60)`. Se o modelo falhar com 429 ou 503 antes de `politica` ou `revogacao`, `Repositorio.reabrir_pendencia_rh` reabre a pendência e registra `pendencia_reaberta`. A nova resposta abre outra invocação com o histórico. O teste cobre 429, 503 e reinício. |
| A2 | Resolvido | `_executar` não marca mais `falhou` a cada evento: o erro intermediário vai para a trilha como `erro_adk`. `Repositorio.falhar` fecha a pendência e registra `falhou` na mesma transação. O teste cobre retry de ramo com sucesso e falha terminal com aprovação pendente. |
| B1 | Resolvido | O README passou a usar `openspec validate --specs --strict`, que roda. |
| B2 | Resolvido | A Garantia 2 aponta `SqliteSessionService`, `abrir_pendencia`, `pendencia_aberta`, `consumir_pendencia` e `responder`. A Garantia 3 traz a frase sobre o modelo. A Arquitetura ganhou os motivos das escolhas. |
| B3 | Resolvido | O README traz o equivalente em bash e os caminhos `scripts/...`. |
| C1 | Resolvido | Nó `registrar_decisao`, sem retry, entre `pedir_aprovacao` e `prov_sensiveis`. |
| C2 | Resolvido | `PedidoPublico.pendencia: Pendencia | None`, com `extra="allow"`. |
| C3 | Resolvido, documentado | `GET /pedidos/{id}` espera o mesmo lock da execução (`Servico.consultar`). |
| C4 | Resolvido | Sem consulta com time vazio. Cargo e nível são validados pelo catálogo carregado do MCP. |
| C5 | Resolvido | O handler de `RequestValidationError` devolve 404 quando o pedido não existe. |

**Achados novos, de severidade baixa e sem bloquear a entrega:**

- **N1. Descrição enganosa do script novo.**
  - Onde: [README.md](../README.md), no parágrafo de `testar_achados_revisao.py`, e a docstring de [scripts/testar_achados_revisao.py](../scripts/testar_achados_revisao.py).
  - Os dois dizem "simuladores Nimbus exclusivos". Na verdade o script usa os serviços compartilhados (`SISTEMAS_URL`, porta 8100, e o MCP na 8765) e chama `POST /admin/reset` no início e no fim.
  - Correção: dizer que ele precisa dos dois serviços no ar e que apaga o estado dos sistemas, como os outros scripts de teste.
  - Aceite: o texto descreve o que o script faz.
- **N2. Observação sobre o `GET` que espera o lock.**
  - Como `GET /pedidos/{id}` espera a execução em andamento, um `GET` feito durante uma admissão pode levar até uns 2 minutos se o Gemini estiver nas retentativas. Clientes com timeout curto podem desistir antes.
  - O avaliador só consulta depois que o `POST` volta, então não há impacto no fluxo dele.
  - Ação opcional: deixar o limite explícito no README.

**Ainda falta:** rodar `uv run python scripts/fluxo_avaliador.py` com o Gemini real e uma cota separada, como validação final. Esta reavaliação não rodou esse fluxo, para não gastar cota.

## Resumo da primeira revisão

| # | Severidade | Achado | Requisito do enunciado |
|---|---|---|---|
| A1 | Alta (risco no fluxo do avaliador) | Falha transitória do Gemini depois de responder uma pendência deixa o pedido em `falhou`, sem como recuperar | Req. 1, 8; passos 3 e 4 |
| A2 | Média | Uma falha de nó que se recupera na retentativa marca o pedido como `falhou` e grava `falha` na trilha | Req. 4, 7, 8 (contrato) |
| B1 | Média | O README manda rodar um comando que falha (`openspec validate` de uma change arquivada) | Passo 12 |
| B2 | Média | Na seção Garantias do README, a Garantia 2 não aponta o trecho que faz a espera sobreviver ao reinício nem o 409, e a Garantia 3 não diz por que não depende do modelo | Entregável, passo 12 |
| B3 | Média | O "Como rodar" só traz comandos do PowerShell | Passo 1 |
| C1 | Baixa | A decisão do gestor pode aparecer duplicada na trilha | Req. 7 |
| C2 | Baixa | A resposta da API não tipa a pendência; o modelo `Pendencia` existe mas não é usado | Contrato |
| C3 | Baixa | Enquanto processa, o pedido aparece como `aguardando_resposta` sem pendência | Contrato |
| C4 | Baixa | Consulta ao MCP com time vazio e `listar_cargos` repetido | Higiene |
| C5 | Baixa | Corpo inválido num pedido inexistente devolve 422 antes do 404 | Contrato |

## O que está conforme

Conferi estes pontos e não precisam de ação:

- `dados/`, `nimbus/` e `testes/` estão idênticos ao `9acdff9`: `git diff --stat 9acdff9 HEAD -- dados nimbus testes` volta vazio.
- Nem `esteira/` nem `scripts/` importam algo de `nimbus/`, e nenhum dos dois lê `dados/diretorio.json`. O diretório é consultado só pelo MCP ([esteira/diretorio.py](../esteira/diretorio.py)).
- `google-adk==2.16.0` fixado em [pyproject.toml](../pyproject.toml) e no `uv.lock`. O `.env` está no `.gitignore` e não aparece no histórico. O [.env.example](../.env.example) não tem segredo.
- A política é calculada em código ([esteira/politica.py](../esteira/politica.py)). O agente só extrai os campos, e o e-mail é derivado em código ([esteira/email.py](../esteira/email.py)).
- Idempotência por sistema ([esteira/sistemas/](../esteira/sistemas/)):
  - e-mail: 201 e 409 contam como sucesso;
  - GitHub: PUT;
  - chat: `Idempotency-Key` estável, calculada a partir do pedido, do canal e do e-mail;
  - nuvem: GET antes de cada tentativa.

  No servidor, o efeito é aplicado antes da espera de 800 ms. Por isso a consulta seguinte a um 504 ou a um timeout já enxerga o papel criado. Não encontrei caminho que produza efeito `duplicado`.
- Os ramos paralelos `prov_*` e `rev_*` se juntam em `JoinNode`. `pedir_aprovacao` é irmão dos ramos de provisionamento, então a pausa não bloqueia os acessos comuns.
- No desligamento, cada recurso da política é consultado antes de ser removido. A nuvem filtra pelo e-mail e recusa atribuições de terceiros, e as remoções são repetidas sem limite enquanto o sistema estiver indisponível.
- As quatro rotas existem, devolvem o objeto com cinco campos e usam 201, 200, 404 e 409 como o contrato pede. A trilha fica em SQLite, ordenada por `seq`, e cada item traz `horario`, `etapa` e `detalhe`.

---

## A1. Falha transitória do Gemini depois de responder uma pendência deixa o pedido em `falhou`, sem como recuperar

**Onde:**
- [esteira/servico.py:63](../esteira/servico.py#L63): `consumir_pendencia` roda antes de `_executar`.
- [esteira/agente.py:40-43](../esteira/agente.py#L40-L43): `HttpRetryOptions(attempts=2, initial_delay=1, max_delay=5)`.

**O problema:** quando o RH responde uma pendência `dado_faltante`, o workflow chama o modelo de novo (`registrar_resposta -> interpretar`). Se essa chamada recebe 429 ou 503 duas vezes seguidas, o que esgota as tentativas em cerca de 6 s:
1. o pedido termina em `falhou`;
2. a pendência já foi consumida;
3. o RH não tem como reenviar a resposta: recebe 409.

O enunciado avisa que o limite do plano gratuito é por minuto e por dia, e que "uma chamada pode levar minutos". O 429 por minuto costuma pedir de 30 a 60 s de espera, então duas tentativas com espera máxima de 5 s não bastam. O passo 4 do avaliador chama o modelo duas vezes seguidas, e o passo 2 depende da primeira chamada.

**Correção sugerida:**
1. Dar mais fôlego à retentativa do modelo: `attempts` entre 5 e 6, `max_delay` de cerca de 60 s, mantendo os códigos 429 e 503. Se possível, respeitar o `retryDelay` que o Gemini manda no 429. Outra opção é pôr um `RetryConfig` no nó do agente, restrito aos erros de cota e indisponibilidade.
2. Fazer a falha do modelo, que ocorre antes de qualquer escrita nos sistemas, não queimar a pendência. Duas formas:
   - reabrir a pendência quando a execução falhar antes de `calcular_politica` ou `calcular_revogacao`;
   - ou só consumir a pendência depois que a retomada passar da interpretação.

   Registrar na trilha o erro e a reabertura.
3. Documentar o comportamento no README, na parte de limitações do ADK ou do modelo.

**Aceite:**
- Simulando dois 429 seguidos na reinterpretação (com um dublê só no script de teste ou com cota esgotada), o pedido continua `aguardando_resposta` com a mesma pendência, ou conclui depois da espera.
- O mesmo vale para a primeira interpretação no `POST /pedidos`: no mínimo, a retentativa ampliada.

## A2. Uma falha de nó que se recupera na retentativa marca o pedido como `falhou` e grava `falha` na trilha

**Onde:** [esteira/servico.py:86-89](../esteira/servico.py#L86-L89).

**Evidência no ADK 2.16.0:** em `google/adk/workflow/_node_runner.py`, entre as linhas 200 e 217 aproximadamente, o `NodeRunner` enfileira um `Event(error_code=...)` antes de chamar `_attempt_retry`. Ou seja, cada tentativa que falha emite um evento de erro, inclusive quando a tentativa seguinte dá certo. O `_executar` trata qualquer `evento.error_code` como falha terminal (`_falhar`), o que tem três efeitos:

1. **Trilha enganosa.** Um `prov_*` que precisou de `RetryConfig` e concluiu deixa uma etapa `falha` na trilha. O requisito 7 pede que cada mudança "se explique depois".
2. **Contrato inconsistente.** Numa admissão com sensíveis, `pedir_aprovacao` emite o `RequestInput` logo no início. Se um `prov_*` esgota as 10 tentativas HTTP e cai no retry do nó, o erro chega depois da pendência. A resposta sai com `situacao: "falhou"` e `pendencia` preenchida. Se a ordem for a inversa, `abrir_pendencia` volta a situação para `aguardando_resposta`. O resultado depende da ordem dos eventos.
3. **Situação provisória visível.** Uma admissão que termina `concluido` passa por `falhou` no meio, e um `GET` nesse intervalo mostra isso.

**Correção sugerida:**
- Não chamar `_falhar` por evento. Registrar o erro intermediário só na trilha, com uma etapa como `erro_no` ou `retentativa_no`. O `AuditoriaPlugin` já grava `erro_adk` e pode ser suficiente.
- Decidir `falhou` só no fim da execução, que é o que o bloco das [linhas 97-113](../esteira/servico.py#L97-L113) já faz:
  - houve exceção propagada; ou
  - o workflow terminou sem `concluir` e sem pendência aberta.
- Se uma pendência estiver aberta mas algum ramo irmão tiver falhado de forma terminal, escolher uma regra única e documentá-la. A sugestão é `falhou` com `pendencia: null`, fechando a pendência.

**Aceite:**
- Com `{"github": {"modo": "indisponivel", "vezes": 12}}`, que força o retry do nó, a admissão da Carla conclui.
- A trilha não tem a etapa `falha`, e nenhum `GET` durante o processo mostra `falhou`.

## B1. O README manda rodar um comando que falha

**Onde:** [README.md:225](../README.md#L225): `openspec validate esteira-de-acessos --strict`.

A change foi arquivada: `openspec/changes/` só tem `archive/`. O comando falha, e o passo 12 confere que o README aponta para coisas que existem.

**Correção:** remover a linha, ou trocá-la por uma validação das specs vigentes em `openspec/specs/` (conferir a sintaxe com `openspec validate --help`).

**Aceite:** todos os comandos do README rodam num clone limpo.

## B2. Seção Garantias do README incompleta frente ao entregável

O enunciado pede, para cada uma das cinco garantias, "o arquivo e o trecho do código que a implementam e por que ela não depende do que o modelo decide". Falta o seguinte:

- **Garantia 2** ([README.md:113-119](../README.md#L113-L119)): o texto diz só que "Pendências e eventos ficam em disco". Falta apontar:
  - `Servico.__init__` com `SqliteSessionService`, em [esteira/servico.py](../esteira/servico.py);
  - `Repositorio.abrir_pendencia` e `Repositorio.consumir_pendencia` ([esteira/repositorio.py](../esteira/repositorio.py)), com o índice único `pendencia_aberta`;
  - `Servico.responder`, que retoma com `invocation_id` e `FunctionResponse`. É isso que garante a espera durante o reinício e o 409 na resposta repetida (passo 7).
- **Garantia 3** ([README.md:121-135](../README.md#L121-L135)): falta a frase sobre por que a garantia não depende do modelo. Por exemplo: a chave de idempotência, a consulta antes da escrita e os status aceitos são fixos no código e independem da saída do agente.
- **Arquitetura:** o enunciado pede "o motivo de cada escolha". Acrescentar uma linha de motivo para:
  - usar um só `LlmAgent`, sem ferramentas;
  - validar pelo MCP em código, e não por ferramentas do agente;
  - o `RetryConfig` do nó somado à retentativa HTTP;
  - usar dois bancos SQLite;
  - a escolha do modelo, considerando cota e latência.

**Aceite:** cada uma das cinco subseções traz arquivo, função ou trecho existente e a frase sobre o modelo.

## B3. O "Como rodar" só traz comandos do PowerShell

**Onde:** [README.md:162-166](../README.md#L162-L166) e [202-231](../README.md#L202-L231): `Copy-Item`, caminhos com `scripts\...`.

O avaliador segue o README num clone limpo e não necessariamente usa Windows.

**Correção:** dar o equivalente em bash (`cp .env.example .env`, `uv run python scripts/...`), ou usar só comandos que funcionam nos dois.

**Aceite:** o passo 1 do avaliador pode ser feito em Linux ou macOS seguindo só o README.

## C1. A decisão do gestor pode aparecer duplicada na trilha

**Onde:** [esteira/workflow.py:154-161](../esteira/workflow.py#L154-L161). `prov_sensiveis` tem `retry_config` e grava `decisao_gestor` antes de provisionar. Se o provisionamento dos sensíveis falhar e o nó repetir, a decisão é gravada de novo.

**Correção:** gravar a decisão num nó sem retry, entre `pedir_aprovacao` e `prov_sensiveis`, ou só quando `ctx.attempt_count == 1`, se o ADK expuser isso.

**Aceite:** exatamente uma etapa `decisao_gestor` por pedido, mesmo forçando falha na nuvem depois da aprovação.

## C2. A resposta da API não tipa a pendência

**Onde:** [esteira/modelos.py:50-55](../esteira/modelos.py#L50-L55) e [66](../esteira/modelos.py#L66). `Pendencia` existe, mas `PedidoPublico.pendencia` é `dict[str, Any]`, então o `response_model` não garante `id`, `tipo` e `mensagem`.

**Correção:** usar `Pendencia | None` em `PedidoPublico`. Se vierem campos extras do payload, permitir com `extra="allow"`. Remover o código que sobrar.

**Aceite:** um `GET` com pendência continua devolvendo `id`, `tipo`, `mensagem`, `gestor` e `acessos_sensiveis`.

## C3. Enquanto processa, o pedido aparece como `aguardando_resposta` sem pendência

**Onde:** [esteira/repositorio.py:58-61](../esteira/repositorio.py#L58-L61). O contrato associa `aguardando_resposta` a uma resposta humana pendente. Um `GET` durante o processamento mostra essa situação com `pendencia: null`.

O enunciado só tem três situações, então não há valor certo para esse estado. Duas saídas:
- documentar esse estado transitório no README;
- ou não expor o pedido no `GET` antes da primeira resposta, gravando o registro só no fim do `POST`. Neste caso o `pedido_id` precisa estar estável para a trilha.

**Aceite:** a escolha está documentada.

## C4. Consulta ao MCP com time vazio e `listar_cargos` repetido

**Onde:** [esteira/workflow.py:60-61](../esteira/workflow.py#L60-L61). Quando `time` é `null`, o código chama `consultar_time("")`, o que gera uma linha inútil em `var/diretorio-consultas.log`. Além disso, `listar_cargos` já foi chamado em `preparar_catalogo`.

**Correção:** só consultar o time se ele foi extraído. Reaproveitar `ctx.state["catalogo"]` para validar cargo e nível, ou manter a consulta de propósito e registrar o motivo.

**Aceite:** nenhuma consulta com argumento vazio no log.

## C5. Corpo inválido num pedido inexistente devolve 422 antes do 404

**Onde:** [esteira/api.py:54-56](../esteira/api.py#L54-L56). O FastAPI valida o corpo antes do handler. Num `pedido_id` inexistente com corpo inválido, a resposta é 422, e o contrato diz que as rotas com `{pedido_id}` respondem 404 quando o pedido não existe.

**Correção (opcional):** receber o corpo como `dict`, conferir se o pedido existe e só então validar com `ResponderPedido`.

**Aceite:** `POST /pedidos/xyz/respostas` com qualquer corpo devolve 404.

---

## Depois das correções

1. Rodar `uv run python scripts/fluxo_avaliador.py` com os serviços no ar e uma cota do Gemini separada da usada no desenvolvimento.
2. Conferir `GET /admin/registro`: nenhum efeito `duplicado`, e intervalos sobrepostos entre sistemas no passo 2.
3. Rodar `git diff --stat 9acdff9 HEAD -- dados nimbus testes`, que deve voltar vazio.
4. Atualizar o README com os novos trechos e arquivar a change.
