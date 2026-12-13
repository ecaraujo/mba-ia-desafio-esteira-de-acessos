## ADDED Requirements

### Requirement: Recuperação e consulta consistente
A API SHALL reabrir a mesma pendência do RH quando uma falha transitória de interpretação esgotar as tentativas antes do provisionamento. Consultas SHALL devolver estados estáveis. A ausência do pedido SHALL ter precedência sobre a validação do corpo.

#### Scenario: Reenvio após indisponibilidade
- **WHEN** o Gemini se recupera e o RH reenvia sua resposta à pendência reaberta
- **THEN** a interpretação usa o histórico da sessão e o pedido pode prosseguir

#### Scenario: Falha terminal com aprovação aberta
- **WHEN** um ramo irmão da aprovação falha definitivamente
- **THEN** o pedido fica em `falhou` com pendência nula

#### Scenario: Pedido ausente com JSON inválido
- **WHEN** o RH responde a um pedido inexistente com corpo inválido
- **THEN** a API responde 404
