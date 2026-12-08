# Revisão do líder técnico — APROVADA com uma correção

Revisão independente de todo o código em `esteira/` (cerca de 870 linhas) contra `docs/enunciado.md`, specs e design. A autoconferência do implementador, mais abaixo, serviu de apoio, mas não substituiu a execução própria.

## Execução independente do fluxo do avaliador

Diferenças deliberadas em relação a `scripts/fluxo_avaliador.py`, para reproduzir o avaliador real:
- **clone limpo** do repositório (sem `var/`), `.env` copiado de `.env.example` com a chave preenchida, `uv sync`, e API subida com o comando do README (`uv run python -m esteira`);
- **um único `POST /admin/reset`**, no passo 1, com o estado acumulando até o passo 10, como no enunciado; o script do implementador reseta entre passos;
- **textos literais do enunciado, com acentos** ("Admissão", "sênior", "É do time Jurídico", "É do time de Dados");
- passo 7 com o **processo da API encerrado à força** e iniciado de novo com o mesmo comando.

Resultado: passos 1 a 11 conformes.
- Passo 2: o pedido estruturado da Carla saiu exato, o verificador deu 0 e houve escritas sobrepostas de sistemas diferentes.
- Passos 3 e 4: as pendências do Rodrigo foram `dado_faltante`; "Jurídico" gerou nova pergunta com outro id (`time: null`, `time_citado: "Jurídico"`), sem nenhum acesso, e "Dados" concluiu com verificador 0.
- Passos 5 e 6: a pendência traz `gestor.nome = "Sofia Arantes"` e os dois sensíveis; com o pedido parado, os não sensíveis já existiam e os sensíveis não; a recusa concluiu com `--sem-sensiveis` 0.
- Passo 7: depois do reinício, a mesma pendência; a aprovação gerou **somente** as escritas `github infraestrutura` e `nuvem deploy-producao`; verificador 0; o reenvio deu 409, sem chamada nova e sem mudança no pedido.
- Passo 8: Renata com verificador 0, 1 registro por canal e 1 atribuição por papel.
- Passos 8 e 10: **zero efeitos `duplicado` no registro inteiro**, acumulado desde o passo 1.
- Passo 9: Marcos com `--desligado` 0; Priscila intacta, e Carla, Renata e Tiago também.
- Passo 10: Priscila com `--desligado` 0, mesmo com o e-mail indisponível 2x.
- Passo 11: a trilha do Tiago tem `pedido_estruturado`, `decisao_gestor` (`aprovado: true`) e 14 `chamada_sistema` com status e resultado; a trilha do Rodrigo tem as duas perguntas e as duas respostas; o log do MCP não está vazio; as rotas com id inexistente dão 404.
- Observação de ambiente: o launcher `nimbus-verificar.exe` falhou de forma intermitente com "Acesso negado" (os error 5, Windows). Rodei de novo com `python -m nimbus.verificar`, que é o mesmo código, e todos deram CONFORME. O launcher voltou a funcionar em seguida. Não é defeito da solução, e o README já documenta o contorno.

## Checkpoints

| Tarefa | Veredito | Evidência |
|---|---|---|
| 1.5 Fundação | Aprovado | `google-adk==2.16.0`; `.env` ignorado; nenhuma chave no índice; `CLAUDE.md` com modo 120000; `git diff 9acdff9 -- dados nimbus testes` vazio |
| 3.4 Política | Aprovado | `politica.py` só lê `dados/politica.json`; `PedidoExtraido` com `extra="forbid"` e sem campo de acesso; e-mail derivado em código |
| 4.7 Idempotência e isolamento | Aprovado | e-mail 409 = ok; PUT do GitHub; chave do chat estável por pedido, canal e e-mail; nuvem com GET antes de **cada** tentativa (`antes=`); timeout de 30 s; remoções endereçadas pelo e-mail da pessoa, e na nuvem por ids filtrados pelo e-mail, com rejeição de dados de terceiros; nenhum "cria e limpa" |
| 5.5 Intérprete e MCP | Aprovado | uma chamada, sem ferramentas, `temperature=0`; catálogo e conferência via MCP (`diretorio.py`); sem leitura de `diretorio.json`; Jurídico virou `null` + `time_citado` na execução real |
| 6.7 Paralelismo, junção e retomada | Aprovado | `pedir_aprovacao` é irmão de `prov_*` no fan-out de `calcular_politica`; `JoinNode` por rota; a retomada só gerou as escritas dos sensíveis |
| 7.3 Trilha | Aprovado | SQLite em `var/esteira.db`, ordenado por `seq`; itens com exatamente `horario`, `etapa` e `detalhe`; disponível depois do reinício |
| 8.5 Contrato | Aprovado **depois da correção A1** | 201/200/404/409; cinco campos em todas as respostas; pendência de aprovação com `gestor` e `acessos_sensiveis` |
| 9.3 Revisão final | Aprovado | achados abaixo; `openspec validate --strict` ok |

## Achados

**A1 — corrigido (contrato).** Quando um nó falha de vez, depois das retentativas, o ADK emite o evento de erro e **também propaga** um `ExceptionGroup` (vindo de `TaskGroup`) para fora de `run_async`. Reproduzi isso com ADK 2.16.0. `Servico._executar` só capturava `RuntimeError`, `ValueError`, `httpx.HTTPError` e `sqlite3.Error`, e por isso a API devolvia **HTTP 500** em vez do objeto do contrato com `situacao: "falhou"`. Correção em `esteira/servico.py`: `_executar` passa a capturar `Exception`, registra o log e só grava a falha se ela ainda não foi gravada. Verifiquei com um runner que reproduz a sequência real (evento de erro e depois `ExceptionGroup`): a resposta agora traz `situacao: "falhou"` e os cinco campos, com um único item `falha` na trilha. Os caminhos felizes não mudam.

Observações que não bloqueiam a aprovação:
- **O1.** `scripts/fluxo_avaliador.py` reseta entre passos e usa textos sem acento, o que o deixa mais brando que o avaliador real. A execução independente acima cobre essa diferença.
- **O2.** Em `validar`, `consultar_time("")` é chamado mesmo quando o time é `null`. É uma consulta MCP a mais, sem efeito funcional.
- **O3.** Se o modelo trocasse um time inexistente por um id válido, só a instrução impediria. O risco foi mitigado com `temperature=0` e `*_citado`, e o caso "Jurídico" se comportou corretamente na execução real.
- **O4.** As mensagens ao RH estão sem acentos. Isso fica fora de escopo ("Tom e redação das mensagens").

---

# Autoconferência do implementador

## Grupo 9 — Fluxo do avaliador e checklist

- `uv run python scripts/fluxo_avaliador.py`: código 0, **11/11 passos**:
  1. Serviços/API responsivos e Marcos com estado inicial.
  2. Carla conforme; intervalos de sistemas distintos sobrepostos.
  3. Rodrigo sem time aguardando RH e sem acessos.
  4. Jurídico rejeitado sem efeitos; Dados aceito e verificador 0.
  5. Sofia identificada; Beatriz com comuns, sem sensíveis.
  6. Recusa concluiu; verificador sem sensíveis 0.
  7. Processo da API encerrado e outro iniciado; mesma pendência/trilha;
     aprovação concluiu; apenas duas escritas sensíveis; verificador 0;
     reenvio 409 sem nenhuma chamada.
  8. Renata concluiu com três 503 no chat e 504 na nuvem; verificador 0,
     exatamente um vínculo por recurso e nenhum efeito duplicado.
  9. Marcos sem acessos; Priscila intacta; revogados refletem o estado anterior.
  10. Priscila desligada após duas indisponibilidades do e-mail; verificador 0.
  11. Trilha do Tiago contém extração, decisão e chamadas; consultas MCP no log.
- `uv run python scripts/conferir_entrega.py`: código 0. Checklist do passo 12:
  - [x] ADK instalado e fixado em 2.16.0.
  - [x] Pastas protegidas idênticas a `9acdff9`.
  - [x] Symlink CLAUDE com modo 120000.
  - [x] `.env` ignorado e não versionado; exemplo sem chave.
  - [x] Nenhuma chave Gemini encontrada no índice.
  - [x] Sem import proibido em esteira/scripts.
  - [x] Sem referência de leitura ao arquivo do diretório na solução.
  - [x] Schema sem e-mail/acessos; objeto público com os cinco campos.
  - [x] Política determinística conferida nos cenários; diretório via MCP.
  - [x] README com as três seções, caminhos e símbolos existentes.
- `openspec validate esteira-de-acessos --strict`: código 0.
- Pylance `workspace/diagnostic`: nenhum diagnóstico.
- Bordas verificadas em comandos focados: pessoa inexistente no desligamento
  e time/cargo inexistentes na admissão geram perguntas sem qualquer chamada
  aos sistemas; `*_citado` preservado. Texto com acentos, e-mail com nome
  composto, união de papel repetido e aprovação booleana estrita passaram.
- A busca de segredos usa um padrão de chave real, em vez de procurar um
  prefixo literal que aparecia na própria instrução da tarefa.

## Verificação OpenSpec — esteira-de-acessos

| Dimensão | Resultado |
|---|---|
| Completude | 33/41 tarefas; 33/33 de implementação verificadas; 8 checkpoints exclusivos do líder em aberto |
| Correção | 29/29 requisitos mapeados; 49 cenários inspecionados; fluxo integrado e verificações focadas passaram |
| Coerência | D1–D12 conferidas; artefatos ajustados às evidências; nenhum diagnóstico Pylance |

### Mapeamento de requisitos e evidências

| Capacidade | Requisitos | Implementação | Evidência |
|---|---:|---|---|
| API de pedidos | 6 | `esteira/api.py:49`, `esteira/servico.py:42`, `esteira/modelos.py:63` | testar_api; curl; clone novo e startup |
| Aprovação de sensíveis | 6 | `esteira/workflow.py:144`, `esteira/servico.py:52`, `esteira/repositorio.py:113` | passos 5–7; processo novo, recusa e 409 |
| Interpretação de pedidos | 4 | `esteira/agente.py:35`, `esteira/diretorio.py:9`, `esteira/workflow.py:46`, `esteira/email.py:4` | testar_agente; passos 2–4 e 9–10; bordas |
| Política de acessos | 4 | `esteira/politica.py:31`, `esteira/politica.py:38`, `esteira/politica.py:46` | conjuntos exatos, deduplicação e verificadores |
| Provisionamento | 6 | `esteira/workflow.py:108`, `esteira/workflow.py:172`, `esteira/sistemas/_http.py:24`, `esteira/sistemas/nuvem.py:16` | testar_sistemas; passos 2, 7–10 |
| Trilha de auditoria | 3 | `esteira/auditoria.py:13`, `esteira/repositorio.py:132`, `esteira/workflow.py:35` | testar_auditoria; passos 7 e 11 |

### Pendências CRITICAL do workflow (não são bugs encontrados)

Não arquivar nem declarar a revisão aprovada até o líder concluir:

1. Tarefa 1.5: revisar fundação.
2. Tarefa 3.4: revisar política e schema.
3. Tarefa 4.7: revisar idempotência e isolamento.
4. Tarefa 5.5: revisar intérprete e acesso MCP.
5. Tarefa 6.7: revisar paralelismo, junção e retomada.
6. Tarefa 7.3: revisar persistência e ordenação da trilha.
7. Tarefa 8.5: revisar contrato campo a campo.
8. Tarefa 9.3: revisão final de código e aceite.

Nenhum requisito funcional sem implementação foi identificado. Nenhum check
aplicável ficou sem inspeção; aprovação independente do líder não foi
substituída por esta autoconferência. Nenhum WARNING ou SUGGESTION adicional.

### Divergências resolvidas

- Base de comparação das pastas corrigida de `main` para `9acdff9`.
- Modelo padrão substituído após 404 real do Google; D11 e tarefa 1.3 alinhadas.
- Schema de transporte compatibilizado sem relaxar validação local.
- Duas bases SQLite após contenção real com o ADK; pendência e trilha
  preservadas em processo novo.
- D2 agora descreve strings de ids conferidas pelo MCP e tipo ausente
  perguntado ao RH, em vez de enums de catálogo congelados.
- D4 descreve `ctx.route`, `TaskGroup`, registro por recurso e duas junções;
  D8 descreve as colunas físicas existentes; D9 não promete saídas de nó
  pelo plugin; plano B fora do grafo descartado após o spike.
- Proposal alinhada ao comando `python -m esteira`, sem entry point novo.

Resultado: implementação validada, **8 checkpoints críticos de revisão
pendentes**. Não pronta para arquivar; change permanece ativa.

## Grupo 8 — API e retomada

- `uv run python scripts/testar_api.py`: código 0, códigos 201/200/404/409/422,
  cinco campos, tipo de resposta validado antes do consumo da pendência.
- Tiago: processo encerrado e outro iniciado; mesma pendência e mesma trilha;
  aprovação concluiu, verificador 0, apenas duas escritas novas (sensíveis).
  Reenvio 409 sem nenhuma chamada adicional no registro.
- `curl.exe`: quatro rotas conferidas (404 para pedido ausente, 422 para
  corpo inválido), sem chamada extra ao modelo.
- Clone novo sem `.env`, com snapshot das mudanças aplicadas: `uv sync` e
  startup via TestClient no interpretador do clone passaram (código 0).
  Chave veio do ambiente local, não foi gravada no clone nem no Git.
- Pylance não reportou diagnósticos em `servico.py`.
- Ajustes do verificador Windows: aceitar ConnectTimeout durante startup e
  aguardar liberação da porta depois de encerrar o processo.
- `acessos.revogados` inclui apenas recursos encontrados, não todo o universo
  examinado; os três clientes retornam se o vínculo existia.
- Desvios: subprocessos usam o Python resolvido pelo `uv run` para permitir
  encerrar o processo da API diretamente. Reinício é real, não um dublê.

## Grupo 7 — Auditoria

- `uv run python scripts/testar_auditoria.py`: código 0, 21 itens em disco
  para Tiago, incluindo extração, pergunta, decisão positiva e chamadas.
- Itens ordenados, cada um com exatamente horario/etapa/detalhe; reabrir
  o repositório recuperou todos os itens sem mudança.
- Plugin registra mensagens, pausas e erros; código grava explicitamente
  os fatos de negócio e cada tentativa HTTP. README conferido por importação.
- Desvios e dúvidas: nenhum.

## Grupo 6 — Workflow e persistência

- Pedido fictício e trilha recuperados por um segundo processo: código 0.
- `uv run python scripts/testar_workflow.py`: código 0; Rodrigo (ausente,
  inválido, corrigido), Carla (concluída e intervalos sobrepostos), Beatriz
  (não sensíveis antes da resposta, gestora correta, recusa), Marcos e
  Priscila (e-mail indisponível duas vezes) passaram com verificador real.
  Priscila permaneceu intacta ao desligar Marcos. Sem efeito duplicado.
- README reescrito nas três seções exigidas; os 21 nós foram conferidos no
  grafo compilado. Pylance: sem erros de sintaxe no workflow.
- Desvio necessário: bancos distintos para sessões ADK e repositório, após
  reproduzir `database is locked` na escrita simultânea do mesmo arquivo.
  D8 e README registram o motivo; a nova execução completa do grupo passou.
- Duas junções distintas impedem que uma rota espere predecessores da outra.
- Dúvidas: nenhuma. A API e o plugin completo vêm nos próximos grupos.

## Grupo 5 — Diretório e intérprete

- Quatro ferramentas MCP chamadas com sucesso; quatro consultas comprovadas
  no log. Gestora de Plataforma: Sofia Arantes.
- Schema rejeita campos extras, inclusive `acessos`, mesmo após normalização
  do JSON Schema para compatibilidade com Gemini. Objeto público com 5 campos.
- `uv run python scripts/testar_agente.py`: código 0, 6/6 textos extraídos
  exatamente conforme esperado, sem dublê; uma chamada por texto.
- Pylance: sem erros de sintaxe no agente.
- Desvios: Gemini 2.5 Flash indisponível para novos usuários (404); substituído
  pelo 3.5 Flash Lite recomendado pelo próprio endpoint. Chave não alterada.
  Removido `additionalProperties` apenas do schema de transporte após erro
  400; validação Pydantic local continua estrita.
- A referência histórica ao 2.5 Flash na tarefa 1.3 descreve a configuração
  inicialmente verificada; a configuração atual usa o modelo validado acima.
- Dúvidas: nenhuma. Ausência de leitura direta e imports proibidos será
  conferida novamente no checklist final.

Os checkpoints `[Revisão]` permanecem exclusivos do líder técnico.

## Grupo 1 — Fundação

- Regras e symlink preexistentes preservados e adicionados ao índice.
- `git ls-files -s CLAUDE.md`: modo `120000`.
- `uv add "google-adk==2.16.0" python-dotenv` e `uv sync`: sucesso.
- `uv run python -c "import google.adk; print(google.adk.__version__)"`: `2.16.0`.
- `git check-ignore .env`: `.env`; nenhum segredo adicionado ao índice.
- API iniciada em subprocesso com `python -m esteira`: HTTP 404 em `/`;
  processo encerrado ao final da verificação.
- `git diff --stat 9acdff9 -- dados nimbus testes`: vazio.
- Desvios: nenhum no código. A comparação contra `main` no cabeçalho de
  tasks não substitui a comparação obrigatória contra `9acdff9`.
- Dúvidas: nenhuma. Sem chamada ao Gemini nesta etapa.

## Grupo 2 — Spike do ADK

- `uv run python scripts/spike_workflow.py`: código 0, dois processos distintos.
- Quatro ramos concluídos antes da pausa em 0,92 s; `interrupt_id` presente.
- Retomada preservou as quatro saídas no `JoinNode`, sem repetir os ramos.
- Design D8 e README atualizados com o comportamento observado.
- Diferenças da hipótese inicial: importação do serviço SQLite pelo módulo
  concreto; pausas como function calls, identidade dos nós em `node_info.path`.
  O primeiro ensaio detectou essas diferenças; após ajustar a instrumentação,
  todas as asserções passaram. Nenhuma alteração no pacote ADK.
- Plano B de execução fora do grafo descartado por não ser necessário.
- Dúvidas: nenhuma; checkpoints de revisão não marcados.

## Grupo 3 — Política e e-mail

- Verificação via `uv run python -` com asserções de igualdade de conjuntos:
  risco/pleno e plataforma/sênior exatamente como nas specs; sensíveis
  infraestrutura/deploy-producao; nenhuma repetição; universo de times correto.
- `derivar_email`: 3/3 exemplos passaram, incluindo nome composto e acentos.
- Importação do nó `calcular_politica` e existência dos arquivos do README:
  código 0. Nenhuma lista ou endereço depende de geração pelo modelo.
- Desvios: o nó determinístico foi adicionado já neste grupo para que a
  referência no README exista; sua ligação ao grafo permanece no grupo 6.
- Dúvidas: nenhuma.

## Grupo 4 — Clientes dos sistemas

- `uv run python scripts/testar_sistemas.py`: código 0, quatro cenários,
  25 chamadas auditadas. GitHub concluiu na terceira tentativa após dois
  503, e repetir preservou o estado. E-mail teve `criado` e `ja_existia`
  após 504. Chat manteve um registro com chave estável. Nuvem reconciliou
  após 504, sem novo POST. Nenhum efeito `duplicado`. Revogações conferidas.
- Cada cenário faz reset; o `finally` desliga falhas e restaura os sistemas.
- Referências dos clientes no README verificadas por importação: código 0.
- Particularidade do ambiente Windows: `uv run nimbus-sistemas` falhou ao
  iniciar o launcher com erro 5 (acesso negado). A alternativa
  `uv run python -m nimbus.sistemas` iniciou o mesmo serviço original,
  sem alterar código protegido; `/admin/registro` respondeu HTTP 200.
- Desvios funcionais: nenhum. O bloqueio do launcher precisa ser considerado
  ao validar o ambiente limpo no grupo 8.
