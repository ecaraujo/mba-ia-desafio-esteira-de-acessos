## Why

O requisito 6 do enunciado exige que o desligamento insista até o sistema voltar. Hoje um ramo pode esgotar suas tentativas e perder do resumo as remoções que já tiveram efeito.

## What Changes

- Repetir consultas e remoções diante de indisponibilidade transitória durante todo o desligamento.
- Registrar cada recurso revogado assim que o cliente confirmar a remoção.

## Capabilities

### Modified Capabilities

- `provisionamento-de-acessos`: recuperação de indisponibilidade prolongada e fidelidade do resumo de revogações.

## Impact

Cliente HTTP, ramos de revogação, cliente de nuvem e documentação das garantias. O contrato público continua com os mesmos campos e códigos.
