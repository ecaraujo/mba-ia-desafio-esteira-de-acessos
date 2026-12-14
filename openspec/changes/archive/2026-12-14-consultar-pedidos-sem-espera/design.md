## Decisions

Preservar em memória a última resposta pública apenas enquanto o processo único executa o POST daquele pedido. Durante a primeira abertura, o ID ainda não está publicado. O GET de outros pedidos segue consultando o SQLite. A trilha continua disponível por sua rota própria.

## Verification

Bloquear o transporte Gemini durante a retomada e uma escrita durante a abertura. Consultar o pedido e outros IDs antes de liberar ambos os bloqueios.
