# Esteira de acessos da Nimbus

O modelo lê o pedido, a política decide o acesso e o código garante efeito único.
Enunciado original: [docs/enunciado.md](docs/enunciado.md).

## Arquitetura

Python 3.12+, Google ADK **2.16.0**, Gemini e FastAPI.
O grafo está em [esteira/workflow.py](esteira/workflow.py), construído por
`construir_workflow`. Os serviços externos não são importados pela solução.

```text
START -> preparar_catalogo -> interpretar -> registrar_extracao -> validar
validar -- incompleto --> perguntar_rh (RequestInput)
                         -> registrar_resposta -> interpretar
validar -- admissao ---> calcular_politica
                         |-> prov_email -----|
                         |-> prov_github ----|
                         |-> prov_chat ------|-> juntar_admissao -> concluir
                         |-> prov_nuvem -----|
                         |-> pedir_aprovacao -> registrar_decisao -> prov_sensiveis --|
validar -- desligamento -> calcular_revogacao
                         |-> rev_email ------|
                         |-> rev_github -----|-> juntar_desligamento -> concluir
                         |-> rev_chat -------|
                         |-> rev_nuvem ------|
```

- `preparar_catalogo` consulta times/cargos/níveis exclusivamente pelo MCP,
  por [esteira/diretorio.py](esteira/diretorio.py).
- `interpretar` é o único `LlmAgent`, criado em
  [esteira/agente.py](esteira/agente.py): `output_schema=PedidoExtraido`,
  sem ferramentas, uma chamada por interpretação. Recebe catálogo e histórico
  RH; não recebe política, não gera e-mail nem lista de acessos.
  Um intérprete basta para extrair os campos em uma chamada. As consultas
  MCP ficam em código para que todo pedido passe pelas mesmas verificações.
- `registrar_extracao` valida a saída em Pydantic e grava o pedido;
  `validar` confere os ids e a pessoa do desligamento pelo MCP.
  Dados ausentes ou inexistentes abrem pergunta sem escrita nos sistemas.
- `calcular_politica` separa acessos comuns e sensíveis em código.
  Quatro nós `prov_*` atendem os sistemas simultaneamente.
- `pedir_aprovacao` é irmão desses quatro nós: sua pausa não impede a criação
  dos comuns. `registrar_decisao` grava a decisão uma vez antes das retentativas
  de `prov_sensiveis`, que só cria após resposta positiva do gestor.
- `calcular_revogacao` usa o universo da política; quatro nós `rev_*` removem
  somente os acessos da pessoa.
- Duas junções `JoinNode` independentes esperam os predecessores da rota
  executada. `concluir` persiste o resultado somente após a junção.
- [esteira/repositorio.py](esteira/repositorio.py) mantém pedidos, pendências,
  acessos e trilha em SQLite; [esteira/auditoria.py](esteira/auditoria.py)
  centraliza a gravação. Resultados são gravados por acesso, sem depender de
  agregação de saídas do modelo.

### Trilha de auditoria

[esteira/servico.py](esteira/servico.py), `Servico`, integra `App`, `Runner`
e sessões SQLite, com um lock de execução. `responder` valida o tipo da
resposta e consome atomicamente a pendência aberta antes de retomar a mesma
invocação. Reenvio recebe 409 antes de executar qualquer nó.
[esteira/api.py](esteira/api.py) expõe:

| Método | Rota | Resultado |
|---|---|---|
| POST | `/pedidos` | 201 até concluir ou pausar |
| POST | `/pedidos/{pedido_id}/respostas` | 200; 409 para pendência inexistente |
| GET | `/pedidos/{pedido_id}` | 200, cinco campos do contrato |
| GET | `/pedidos/{pedido_id}/trilha` | 200, lista ordenada |

Pedido inexistente retorna 404. Para um pedido publicado, campos inválidos ou
uma resposta incompatível com a pendência retornam 422. Um corpo JSON com
codificação de caracteres inválida retorna 400. A pendência continua aberta
quando a validação da resposta falha.
No processo único da API, o GET devolve o último estado publicado, inclusive
durante as retentativas do Gemini. Durante o primeiro POST, o ID só fica
disponível para consulta quando houver uma primeira resposta. Até lá, tanto
o pedido quanto a trilha devolvem 404. Após a publicação, a trilha inclui
os eventos registrados desde a abertura. A rota de respostas verifica o ID
antes de decodificar o corpo. Enquanto uma resposta do RH ou do gestor está
em processamento, GET devolve a versão anterior do pedido. Ao terminar o POST, a nova versão
fica disponível. Eventos intermediários ficam na trilha como
`erro_adk`. Uma falha terminal fecha qualquer pendência aberta na mesma
transação que registra `falhou`.

[esteira/auditoria.py](esteira/auditoria.py), `AuditoriaPlugin`, registra
mensagens, perguntas `RequestInput` e erros dos eventos ADK. As funções do
workflow gravam explicitamente a extração, a política e a decisão do gestor;
os clientes gravam cada tentativa HTTP (sistema, operação, recurso, tentativa,
status e resposta). A extração não depende de o plugin receber a saída do
agente como saída de nó. `Repositorio.trilha` ordena pelo contador persistido
e devolve itens com `horario`, `etapa` e `detalhe`.

### Particularidades do ADK e contornos

- [scripts/spike_workflow.py](scripts/spike_workflow.py) comprovou os quatro
  ramos concluídos antes de devolver a pausa (0,92 s para ramos de 0,8 s).
  Outro processo retomou a mesma invocação: o `JoinNode` preservou as saídas
  sem reexecutar os irmãos. Não foi necessário executar sensíveis fora do grafo.
- `SqliteSessionService` precisa ser importado de
  `google.adk.sessions.sqlite_session_service`; não é exportado por `sessions`.
- `RequestInput` vira uma chamada `adk_request_input` em `Event.content`.
  A resposta usa `FunctionResponse` com o mesmo id e `invocation_id`.
  Nós de código compartilham `author` com o workflow: a identidade está
  em `node_info.path`, não em `author`.
- Sessões ADK ficam em `var/sessoes-adk.db`; pedidos/trilha em `var/esteira.db`.
  Usar o mesmo arquivo causou `database is locked` entre a escrita síncrona
  da trilha e a transação assíncrona do ADK. Separar arquivos elimina esse
  ciclo sem descartar eventos. Ambos precisam ser preservados no reinício.
- O endpoint recusou `gemini-2.5-flash` com 404 para novos usuários.
  O padrão passou ao `gemini-3.5-flash-lite`, recomendado pela API e validado
  nos seis textos de [scripts/testar_agente.py](scripts/testar_agente.py).
  Uma chamada por interpretação limita consumo e latência. A cota disponível
  depende do projeto do AI Studio. Para 429 e 503, o SDK faz até seis tentativas,
  com espera exponencial e jitter até 60 s. A versão do SDK fixada no projeto
  calcula a espera localmente e não aplica o `retryDelay` do servidor.
  Se as tentativas se esgotarem ao
  interpretar uma resposta do RH antes da política ou revogação, a API reabre
  a mesma pendência e registra o motivo. Reenviar a resposta inicia uma nova
  invocação na mesma sessão com o histórico do RH, pois o ADK já consumiu
  o interrupt anterior.
- O endpoint 2.5 rejeitou `additionalProperties` no schema de transporte
  (400). [esteira/modelos.py](esteira/modelos.py) omite essa propriedade no
  JSON Schema enviado, mas mantém `extra="forbid"` na validação local.

## Garantias

### 1. Quem decide acesso é a política

[esteira/politica.py](esteira/politica.py), `calcular_acessos`: união sem
repetição de `todos`, `por_time[time]` e `por_nivel[nivel]` de
[dados/politica.json](dados/politica.json).
`separar_sensiveis` usa exclusivamente o bloco `sensiveis`.
O nó `calcular_politica` guarda o resultado no estado do workflow.
O schema do modelo rejeita acessos extras; não há decisão de autorização por LLM.
[esteira/email.py](esteira/email.py), `derivar_email`: NFKD, sem acentos,
primeiro nome e último sobrenome, em minúsculas.

### 2. Nada sensível sem o gestor

[esteira/workflow.py](esteira/workflow.py), `pedir_aprovacao` emite
`RequestInput` com gestor obtido pelo MCP e os acessos calculados.
`registrar_decisao` valida `RespostaGestor` e `prov_sensiveis` só chama os clientes se
`aprovado` for verdadeiro; recusa termina sem sensíveis.
A decisão é o booleano enviado pelo gestor. Em [servico.py](esteira/servico.py),
`Servico.__init__` usa `SqliteSessionService` para preservar a sessão.
Em [repositorio.py](esteira/repositorio.py), `abrir_pendencia` persiste a pausa,
o índice único `pendencia_aberta` garante uma espera por pedido e
`consumir_pendencia` fecha a pausa atomicamente. `Servico.responder` retoma
a aprovação com seu `invocation_id` e uma `FunctionResponse`. O reenvio
encontra a pendência fechada e recebe 409.

### 3. Cada acesso acontece uma vez só

| Sistema | Arquivo e trecho | Proteção antes de repetir |
|---|---|---|
| E-mail | [email.py](esteira/sistemas/email.py), `criar` | 201/409 = sucesso |
| GitHub | [github.py](esteira/sistemas/github.py), `criar` | PUT idempotente |
| Chat | [chat.py](esteira/sistemas/chat.py), `criar` | Idempotency-Key SHA-256 de pedido/canal/e-mail, estável |
| Nuvem | [nuvem.py](esteira/sistemas/nuvem.py), `criar` | GET por e-mail antes de **cada tentativa**; papel existente impede POST |

[esteira/sistemas/_http.py](esteira/sistemas/_http.py),
`ClienteHTTP.executar_com_retentativa` audita cada tentativa. Nas falhas 5xx,
de rede ou de timeout (30 s), a espera cresce de 0,5 a 8 s, com jitter.
Na admissão, cada operação tem até 10 tentativas e os nós de provisionamento
usam `RetryConfig(max_attempts=3)`. No desligamento, cada consulta e remoção
continua tentando enquanto o sistema estiver indisponível.
O cliente trata falhas de cada chamada. A retentativa do nó de admissão
recupera o ramo quando uma operação esgota suas tentativas. As chaves,
as consultas antes das escritas e os status aceitos são definidos em código,
independentemente do que o modelo extraiu.

### 4. Os quatro sistemas em paralelo

[esteira/workflow.py](esteira/workflow.py), `construir_workflow`:
fan-out explícito para quatro nós `prov_*` ou `rev_*`, com `JoinNode`
por rota. Dentro de cada ramo, `TaskGroup` executa recursos independentes.
O grafo, não o modelo, determina a concorrência e a junção.
[scripts/testar_workflow.py](scripts/testar_workflow.py), `sobrepostos`,
confere intervalos de escritas de sistemas diferentes no registro real.

### 5. Desligamento não deixa sobra e não toca em terceiros

[esteira/politica.py](esteira/politica.py), `universo_revogacao`, inclui todos
os times/canais, inclusive sensíveis.
As funções `revogar` dos clientes consultam e verificam o estado final.
E-mail/GitHub/chat removem pelo e-mail da pessoa; a nuvem consulta por esse
e-mail, rejeita dados de terceiros e remove somente os ids filtrados,
até não restar atribuição. DELETE 404 é sucesso sem efeito adicional.
O ramo grava cada remoção confirmada em `acessos.revogados` enquanto os
demais recursos continuam em paralelo. A junção aguarda todos os ramos.
As remoções não dependem de seleção do modelo nem de aprovação humana.

## Como rodar

Na raiz do projeto, com Python 3.12+ e [uv](https://docs.astral.sh/uv/):

```powershell
Copy-Item .env.example .env
```

Em bash (Linux ou macOS), use `cp .env.example .env`. Preencha
`GOOGLE_API_KEY` no arquivo local e execute `uv sync` na raiz.

Variáveis de [.env.example](.env.example):

| Variável | Valor |
|---|---|
| `GOOGLE_API_KEY` | Chave do Google AI Studio (obrigatória) |
| `GOOGLE_GENAI_USE_VERTEXAI` | `FALSE` |
| `ESTEIRA_MODELO` | `gemini-3.5-flash-lite`; use um modelo com cota disponível |
| `NIMBUS_SISTEMAS_URL` | `http://localhost:8100` |
| `NIMBUS_DIRETORIO_URL` | `http://localhost:8765/mcp` |

Em três terminais separados, sempre na raiz:

```powershell
uv run nimbus-sistemas
uv run nimbus-diretorio
uv run python -m esteira
```

Se o Windows bloquear os launchers `.exe` com erro 5 (acesso negado), os
comandos equivalentes dos serviços originais são:

```powershell
uv run python -m nimbus.sistemas
uv run python -m nimbus.diretorio_mcp
```

A API escuta em `http://localhost:8000`; `/` retorna 404.
Não remova `var/` durante a espera humana. Reiniciar no meio de escritas
ou processar múltiplos pedidos simultâneos não faz parte do enunciado.
A chave fica somente no `.env`, ignorado pelo Git.

Verificações disponíveis (os dois serviços externos devem estar no ar,
exceto no spike):

```powershell
uv run python scripts/spike_workflow.py
uv run python scripts/testar_sistemas.py
uv run python scripts/testar_agente.py
uv run python scripts/testar_workflow.py
uv run python scripts/testar_auditoria.py
uv run python scripts/testar_api.py
```

Os scripts de sistemas/workflow fazem reset dos serviços: não execute
durante um pedido real. Os scripts do agente/workflow consomem cota Gemini.
**Antes de rodar `uv run python scripts/testar_achados_revisao.py`, termine
qualquer teste manual cujo estado precise preservar.** O script usa os serviços
Nimbus já em execução nos endereços configurados (por padrão, sistemas em
`localhost:8100` e diretório MCP em `localhost:8765/mcp`). Ele chama
`POST /admin/reset` no início e ao encerrar, restaurando os acessos iniciais
e apagando o registro de chamadas dos sistemas. As respostas HTTP do Gemini
são simuladas para testar erros 429 e 503.

`testar_api.py` inicia e encerra sua própria API na porta 8000 (deixe-a livre),
encerra o processo de verdade e inicia outro durante a aprovação do Tiago,
conferindo a pendência, a trilha e o 409 no reenvio. No Windows, espera
também a liberação da porta antes de iniciar o processo seguinte.

Para o fluxo completo, suba os serviços Nimbus e deixe a porta 8000 livre.
A validação das specs usa a CLI `openspec` disponível no PATH.

```powershell
uv run python scripts/fluxo_avaliador.py
uv run python scripts/conferir_entrega.py
openspec validate --specs --strict
```

O fluxo faz resets entre cenários, usa Gemini real e encerra/reinicia sua
própria API no passo 7. Ao terminar, encerra a API e desliga todas as falhas.
Para usar sua API existente e fazer o reinício manual com Ctrl+C, execute
`uv run python scripts/fluxo_avaliador.py --reinicio-manual`.
Os verificadores são executados com o mesmo interpretador
(`python -m nimbus.verificar`), equivalente a `uv run nimbus-verificar`.
`conferir_entrega.py` verifica o índice do Git: inclua os arquivos pretendidos
com `git add` antes de executá-lo; ele não exibe a chave do `.env`.

Evidências, autoconferências por grupo e a revisão do líder técnico:
[revisao.md](openspec/changes/archive/2026-12-07-esteira-de-acessos/revisao.md).
A change foi aprovada e arquivada; as specs vigentes estão em
`openspec/specs/`. Nenhum script faz commit ou push.
