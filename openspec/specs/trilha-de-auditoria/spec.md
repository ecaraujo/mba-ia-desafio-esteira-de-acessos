# trilha-de-auditoria Specification

## Purpose

Mantém, para cada pedido, um histórico ordenado e persistente que explica toda mudança de acesso: o que foi entendido, o que foi perguntado, quem decidiu e o que cada sistema respondeu.
## Requirements
### Requirement: Conteúdo da trilha
A trilha de cada pedido SHALL registrar, em ordem, itens com `horario`, `etapa` e `detalhe` para: o texto recebido; o pedido estruturado extraído pelo agente; cada pergunta ao RH e cada resposta; a lista de acessos calculada pela política; a pendência de aprovação e a decisão do gestor; cada chamada aos sistemas (sistema, operação, recurso, tentativa, status HTTP e resultado); e a conclusão ou falha.

#### Scenario: Trilha do Tiago
- **WHEN** `GET /pedidos/{id}/trilha` é consultado para o pedido do Tiago
- **THEN** a lista contém o pedido estruturado, a decisão `aprovado: true` do gestor e uma entrada por chamada aos sistemas com o resultado de cada uma

#### Scenario: Retentativas visíveis
- **WHEN** uma chamada falha com 503 e é repetida
- **THEN** a trilha mostra a tentativa com 503 e a tentativa seguinte com seu resultado

### Requirement: Pedido extraído aparece na trilha
O pedido estruturado SHALL ser gravado na trilha por código do workflow, sem depender de o plugin enxergar a saída do agente como saída de nó.

#### Scenario: Extração registrada
- **WHEN** o agente termina a interpretação
- **THEN** a trilha tem uma etapa com o pedido estruturado completo

### Requirement: Trilha persistente
A trilha SHALL ser gravada em disco e continuar disponível após reiniciar a API.

#### Scenario: Consulta após reinício
- **WHEN** a API é reiniciada
- **THEN** `GET /pedidos/{id}/trilha` devolve os mesmos itens de antes mais os posteriores

### Requirement: Erros intermediários e decisões humanas
A trilha SHALL distinguir tentativas recuperáveis de falhas terminais e registrar uma única decisão por aprovação.

#### Scenario: Retentativa recuperada
- **WHEN** o nó de provisionamento repete e conclui
- **THEN** o erro intermediário aparece na trilha e o pedido conclui sem etapa `falha`

#### Scenario: Retentativa após aprovação
- **WHEN** o nó de provisionamento sensível repete após autorização do gestor
- **THEN** a decisão do gestor aparece exatamente uma vez
