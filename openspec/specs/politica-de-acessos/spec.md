# politica-de-acessos Specification

## Purpose

Define, de forma determinística e a partir de `dados/politica.json`, exatamente quais acessos cada pessoa recebe e quais deles são sensíveis, sem participação do modelo.

## Requirements

### Requirement: Soma dos três blocos da política
O sistema SHALL calcular os acessos de uma admissão como a união sem repetição dos blocos `todos`, `por_time[time]` e `por_nivel[nivel]` de `dados/politica.json`, cobrindo e-mail, times do GitHub, canais do chat e papéis na nuvem. O cálculo MUST ser código, sem importar nada de `nimbus/`.

#### Scenario: Risco pleno
- **WHEN** time é `risco` e nível é `pleno`
- **THEN** os acessos são: conta de e-mail; GitHub `risco`; canais `geral`, `avisos`, `risco`; papéis `leitura-basica`, `risco-leitura`, `deploy-homolog`

#### Scenario: Plataforma sênior
- **WHEN** time é `plataforma` e nível é `senior`
- **THEN** os acessos são: conta de e-mail; GitHub `plataforma`, `infraestrutura`; canais `geral`, `avisos`, `plataforma`; papéis `leitura-basica`, `infra-leitura`, `deploy-homolog`, `deploy-producao`

#### Scenario: Papel repetido entre blocos
- **WHEN** o mesmo acesso aparece em dois blocos
- **THEN** ele entra uma única vez na lista

### Requirement: Separação de sensíveis
O sistema SHALL marcar como sensível todo acesso calculado que conste no bloco `sensiveis` da política, e somente esses.

#### Scenario: Sensíveis de plataforma sênior
- **WHEN** a lista de plataforma sênior é calculada
- **THEN** os sensíveis são GitHub `infraestrutura` e nuvem `deploy-producao`, e os demais são não sensíveis

#### Scenario: Perfil sem sensíveis
- **WHEN** a lista de risco pleno é calculada
- **THEN** nenhum acesso é sensível e não há pendência de aprovação

### Requirement: O modelo não decide acesso
A saída do modelo SHALL conter apenas tipo, pessoa, time, cargo e nível. O sistema MUST NOT aceitar do modelo nenhuma lista de acessos, acréscimo ou remoção.

#### Scenario: Acessos vindos só da política
- **WHEN** uma admissão é concluída
- **THEN** `nimbus-verificar` com o time, cargo e nível da pessoa sai com código 0 (ou com `--sem-sensiveis` quando o gestor recusou)

### Requirement: Escopo de revogação pela política
Para o desligamento, o sistema SHALL considerar como candidatos à revogação todos os times do GitHub, canais e papéis que aparecem em qualquer bloco da política, incluindo os sensíveis, além da conta de e-mail.

#### Scenario: Universo de revogação
- **WHEN** um desligamento é processado
- **THEN** são verificados os times GitHub `pagamentos`, `risco`, `plataforma`, `infraestrutura`, `dados`, os canais `geral`, `avisos`, `pagamentos`, `risco`, `plataforma`, `dados` e as atribuições de nuvem da pessoa
