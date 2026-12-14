## MODIFIED Requirements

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
