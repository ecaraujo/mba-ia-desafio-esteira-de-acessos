# api-de-pedidos Specification

## Purpose

Expõe ao RH e aos gestores, em `http://localhost:8000`, o contrato HTTP exato do enunciado para abrir pedidos, responder pendências e consultar pedidos e trilhas.
## Requirements
### Requirement: Objeto de pedido
As rotas `POST /pedidos`, `POST /pedidos/{pedido_id}/respostas` e `GET /pedidos/{pedido_id}` SHALL devolver o mesmo objeto JSON com exatamente os campos `pedido_id`, `situacao`, `pendencia`, `pedido` e `acessos`. `situacao` é `aguardando_resposta`, `concluido` ou `falhou`; `pendencia` é `null` ou um objeto com `id`, `tipo` (`dado_faltante` ou `aprovacao`) e `mensagem`; `acessos` tem `criados` e `revogados`.

#### Scenario: Pedido concluído
- **WHEN** `GET /pedidos/{id}` é chamado para a Carla
- **THEN** a resposta é 200 com `situacao: "concluido"`, `pendencia: null`, `pedido` com tipo, pessoa, time, cargo e nível, e `acessos.criados` com itens que identificam sistema e recurso

#### Scenario: Pendência de aprovação
- **WHEN** a pendência é de aprovação
- **THEN** o objeto `pendencia` também traz o gestor responsável e os acessos sensíveis em questão

### Requirement: Abrir pedido
`POST /pedidos` com `{"texto": "..."}` SHALL responder 201 com o objeto de pedido quando o pedido conclui ou para esperando resposta humana.

#### Scenario: Abertura que precisa de resposta
- **WHEN** o RH envia o texto do Rodrigo sem time
- **THEN** a resposta é 201 com `situacao: "aguardando_resposta"` e `pendencia.tipo: "dado_faltante"`

#### Scenario: Corpo inválido
- **WHEN** o corpo não tem `texto`
- **THEN** a resposta é 422

### Requirement: Responder pendência
`POST /pedidos/{pedido_id}/respostas` com `{"pendencia_id": "...", "resposta": {...}}` SHALL responder 200 com o objeto de pedido atualizado. A resposta é `{"texto": "..."}` para `dado_faltante` e `{"aprovado": true|false}` para `aprovacao`.

#### Scenario: Pendência inexistente
- **WHEN** o `pendencia_id` não é a pendência aberta do pedido
- **THEN** a resposta é 409 e nada muda

#### Scenario: Pedido inexistente
- **WHEN** o `pedido_id` não existe
- **THEN** a resposta é 404

### Requirement: Consultar pedido e trilha
`GET /pedidos/{pedido_id}` SHALL responder 200 com o objeto de pedido, e `GET /pedidos/{pedido_id}/trilha` SHALL responder 200 com a lista ordenada de itens com `horario`, `etapa` e `detalhe`. Ambos respondem 404 para pedido inexistente.

#### Scenario: Trilha de pedido inexistente
- **WHEN** `GET /pedidos/nao-existe/trilha` é chamado
- **THEN** a resposta é 404

### Requirement: Chamada síncrona até concluir ou pausar
Cada chamada de abertura ou resposta SHALL devolver somente quando o pedido conclui, falha ou para esperando uma resposta humana.

#### Scenario: Admissão sem sensíveis
- **WHEN** a Carla é admitida
- **THEN** a própria resposta do `POST /pedidos` já vem com `situacao: "concluido"`

### Requirement: Execução e configuração
A API SHALL subir em `http://localhost:8000` com um único comando documentado, ler a chave do Gemini do `.env` e nunca ter segredo versionado; `.env.example` lista as variáveis sem valores secretos.

#### Scenario: Ambiente limpo
- **WHEN** o avaliador copia `.env.example` para `.env`, preenche a chave, roda `uv sync` e o comando do README
- **THEN** a API responde em `http://localhost:8000`

### Requirement: Recuperação e consulta consistente
A API SHALL reabrir a mesma pendência do RH quando uma falha transitória de interpretação esgotar as tentativas antes do provisionamento. Consultas SHALL devolver o último estado publicado imediatamente, inclusive durante outra execução. A ausência do pedido SHALL ter precedência sobre a validação do corpo.

#### Scenario: Reenvio após indisponibilidade
- **WHEN** o Gemini se recupera e o RH reenvia sua resposta à pendência reaberta
- **THEN** a interpretação usa o histórico da sessão e o pedido pode prosseguir

#### Scenario: Falha terminal com aprovação aberta
- **WHEN** um ramo irmão da aprovação falha definitivamente
- **THEN** o pedido fica em `falhou` com pendência nula

#### Scenario: Pedido ausente com JSON inválido
- **WHEN** o RH responde a um pedido inexistente com corpo inválido
- **THEN** a API responde 404

#### Scenario: Consulta durante abertura ou resposta
- **WHEN** o GET ocorre antes da publicação da primeira resposta ou enquanto uma resposta humana está sendo processada
- **THEN** a consulta retorna imediatamente 404 na abertura ou 200 com o último resultado publicado na retomada. Outros pedidos continuam consultáveis.

### Requirement: Visibilidade da trilha e precedência da publicação
As rotas de trilha e resposta SHALL consultar a publicação do ID antes de expor eventos ou decodificar o corpo.

#### Scenario: Trilha durante a abertura
- **WHEN** o primeiro POST está em andamento e já há eventos internos
- **THEN** a trilha e o pedido respondem 404 até a publicação, quando a trilha passa a expor os eventos desde o início

#### Scenario: Corpo com codificação inválida
- **WHEN** chega uma resposta com bytes inválidos para um pedido inexistente
- **THEN** a API responde 404
