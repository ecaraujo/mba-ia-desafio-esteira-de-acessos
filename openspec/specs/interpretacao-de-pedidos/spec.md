# interpretacao-de-pedidos Specification

## Purpose

Transforma o pedido do RH, escrito em português livre, num pedido estruturado conferido no diretório da Nimbus pelo servidor MCP, e pergunta ao RH sempre que falta um dado ou o dado não existe.

## Requirements

### Requirement: Extração do pedido estruturado
O sistema SHALL extrair do texto livre um pedido estruturado com `tipo` (`admissao` ou `desligamento`) e `pessoa` (nome completo) e, na admissão, `time`, `cargo` e `nivel` expressos pelos ids do diretório. O sistema MUST NOT inventar valor ausente no texto: campo não citado fica vazio.

#### Scenario: Admissão completa
- **WHEN** o RH envia "Admissão da Carla Mendes, engenheira de software plena no time de Risco, início em 10/03."
- **THEN** o pedido estruturado é `{"tipo": "admissao", "pessoa": "Carla Mendes", "time": "risco", "cargo": "engenheiro-de-software", "nivel": "pleno"}`

#### Scenario: Flexão de gênero e acentos
- **WHEN** o texto diz "engenheira de software sênior" ou "analista de produto júnior"
- **THEN** o cargo é `engenheiro-de-software` ou `analista-de-produto` e o nível é `senior` ou `junior`

#### Scenario: Desligamento
- **WHEN** o RH envia "Desligamento do Marcos Vieira, último dia 30/04."
- **THEN** o pedido estruturado é `{"tipo": "desligamento", "pessoa": "Marcos Vieira"}`

#### Scenario: Campo ausente não é inventado
- **WHEN** o texto de admissão não cita o time
- **THEN** o campo `time` do pedido estruturado fica vazio

### Requirement: Conferência no diretório pelo MCP
O sistema SHALL conferir time, cargo e nível de uma admissão, e a pessoa de um desligamento, consultando o diretório exclusivamente pelo servidor MCP (`listar_times`, `consultar_time`, `listar_cargos`, `consultar_colaborador`). O sistema MUST NOT ler `dados/diretorio.json` diretamente.

#### Scenario: Consulta registrada
- **WHEN** um pedido é interpretado
- **THEN** `var/diretorio-consultas.log` ganha ao menos uma linha de consulta

#### Scenario: Valor existente no diretório
- **WHEN** o time citado é "Dados"
- **THEN** a conferência pelo MCP resolve o id `dados` e o gestor do time

### Requirement: Pergunta ao RH quando falta dado ou ele não existe
Quando falta um dado obrigatório, ou quando time, cargo, nível ou pessoa não existem no diretório, o sistema SHALL parar e abrir uma pendência `dado_faltante` com uma pergunta ao RH. Nenhum acesso MUST ser criado ou revogado antes da resposta.

#### Scenario: Time ausente
- **WHEN** o RH envia "Admissão do Rodrigo Salles como analista de produto pleno, começa semana que vem"
- **THEN** a situação é `aguardando_resposta`, a pendência é `dado_faltante` perguntando o time e `GET /admin/estado?email=rodrigo.salles@nimbus.dev` não traz nenhum acesso

#### Scenario: Time inexistente gera nova pergunta
- **WHEN** a pendência do Rodrigo é respondida com "É do time Jurídico"
- **THEN** o pedido continua `aguardando_resposta` com nova pendência `dado_faltante` (id diferente) e nada é criado

#### Scenario: Resposta válida retoma o fluxo
- **WHEN** a pendência é respondida com "É do time de Dados"
- **THEN** o pedido segue com `time = dados` e conclui com os acessos da política

#### Scenario: Pessoa inexistente no desligamento
- **WHEN** o desligamento cita alguém que não está no diretório
- **THEN** o pedido abre pendência `dado_faltante` e nada é revogado

### Requirement: Endereço de e-mail derivado do nome
O sistema SHALL derivar o e-mail como primeiro nome e último sobrenome, em minúsculas, sem acentos, separados por ponto, seguidos de `@nimbus.dev`. A derivação MUST ser feita em código, não pelo modelo.

#### Scenario: Nome com acento e sobrenome do meio
- **WHEN** a pessoa é "Ana Maria Conceição Araújo"
- **THEN** o e-mail é `ana.araujo@nimbus.dev`

#### Scenario: Nome simples
- **WHEN** a pessoa é "Carla Mendes"
- **THEN** o e-mail é `carla.mendes@nimbus.dev`
