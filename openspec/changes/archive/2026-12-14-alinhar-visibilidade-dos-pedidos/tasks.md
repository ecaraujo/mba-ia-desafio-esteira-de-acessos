## Correções e verificação

- [x] N3 Uniformizar a publicação da trilha e do pedido e conferir as duas rotas durante a abertura.
- [x] C5 Verificar o ID antes de ler o corpo e testar JSON com codificação inválida.
- [x] Conferir o fluxo do avaliador, as pastas protegidas e a validação do OpenSpec.

A regressão passou durante e após a abertura do pedido. O roteiro com Gemini
real passou nos 11 passos, incluindo reinício da API, escritas sobrepostas e
ausência de efeitos duplicados. O checklist do passo 12, os dez testes dos
simuladores e a validação estrita da change também passaram.
