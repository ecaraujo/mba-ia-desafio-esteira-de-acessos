## ADDED Requirements

### Requirement: Erros intermediários e decisões humanas
A trilha SHALL distinguir tentativas recuperáveis de falhas terminais e registrar uma única decisão por aprovação.

#### Scenario: Retentativa recuperada
- **WHEN** o nó de provisionamento repete e conclui
- **THEN** o erro intermediário aparece na trilha e o pedido conclui sem etapa `falha`

#### Scenario: Retentativa após aprovação
- **WHEN** o nó de provisionamento sensível repete após autorização do gestor
- **THEN** a decisão do gestor aparece exatamente uma vez
