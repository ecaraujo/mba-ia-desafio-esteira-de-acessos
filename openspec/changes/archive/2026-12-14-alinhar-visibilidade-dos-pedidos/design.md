## Decisions

Aplicar a consulta pública existente ao ID nas rotas de trilha e resposta, antes do processamento do FastAPI. Isso preserva o schema de entrada no OpenAPI e permite auditar o pedido desde o início no SQLite. Uma vez publicado o ID, a trilha continua exibindo eventos em ordem.

## Verification

Consultar a trilha antes e depois da publicação e enviar bytes inválidos a pedidos existentes e ausentes.
