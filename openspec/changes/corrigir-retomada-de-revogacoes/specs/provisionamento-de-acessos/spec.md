## MODIFIED Requirements

### Requirement: Retentativa até concluir
Diante de indisponibilidade transitória, erro de rede ou timeout, o sistema SHALL repetir a operação com espera crescente limitada. Na admissão admite-se um limite de tentativas. No desligamento, consultas e remoções SHALL continuar até a recuperação do sistema.

#### Scenario: Chat indisponível três vezes
- **WHEN** o chat responde 503 três vezes na admissão de Renata
- **THEN** o pedido conclui e cada canal dela tem exatamente um registro

#### Scenario: E-mail indisponível no desligamento
- **WHEN** o e-mail responde 503 duas vezes no desligamento de Priscila
- **THEN** o pedido conclui e o verificador de desligamento sai com código 0

#### Scenario: Indisponibilidade prolongada
- **WHEN** uma consulta ou remoção falha mais de trinta vezes consecutivas por indisponibilidade e depois o sistema se recupera
- **THEN** o mesmo pedido conclui e a trilha contém as tentativas com seus resultados

## ADDED Requirements

### Requirement: Registro das remoções confirmadas
O pedido SHALL registrar cada acesso efetivamente revogado uma única vez assim que sua remoção for confirmada, inclusive enquanto outras remoções do mesmo ramo aguardam o sistema.

#### Scenario: Progresso parcial de um ramo
- **WHEN** um canal já foi removido e outro ainda aguarda a recuperação do chat
- **THEN** o primeiro já consta em `acessos.revogados` e ao final ambos constam exatamente uma vez

#### Scenario: Remoção aplicada antes do erro
- **WHEN** o sistema remove um vínculo da pessoa e responde 504
- **THEN** a revogação confirmada consta uma vez no resumo e a trilha preserva o erro recebido
