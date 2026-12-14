## Why

Durante a abertura, a consulta ao pedido e a consulta à trilha discordam sobre a publicação do ID (N3). A decodificação do corpo de uma resposta também pode antecipar um erro HTTP para um ID ausente (C5).

## What Changes

Verificar a publicação do pedido antes de expor sua trilha ou processar o corpo de uma resposta.

## Capabilities

### Modified Capabilities

- `api-de-pedidos`: visibilidade consistente nas rotas por ID.

## Impact

Rotas FastAPI, documentação do contrato e regressões HTTP.
