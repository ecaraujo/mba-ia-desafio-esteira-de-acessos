## ADDED Requirements

### Requirement: Visibilidade da trilha e precedência da publicação
As rotas de trilha e resposta SHALL consultar a publicação do ID antes de expor eventos ou decodificar o corpo.

#### Scenario: Trilha durante a abertura
- **WHEN** o primeiro POST está em andamento e já há eventos internos
- **THEN** a trilha e o pedido respondem 404 até a publicação, quando a trilha passa a expor os eventos desde o início

#### Scenario: Corpo com codificação inválida
- **WHEN** chega uma resposta com bytes inválidos para um pedido inexistente
- **THEN** a API responde 404
