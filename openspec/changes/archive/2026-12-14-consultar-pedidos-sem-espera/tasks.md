## Implementação

- [x] Corrigir as descrições do script e conferir os endpoints e os resets no código.
- [x] Retirar a espera do GET, preservar o contrato e testar as consultas durante abertura e retomada.
- [x] Validar a especificação e a entrega.

O ensaio passou com serviços de teste nas portas 18100 e 18765. Durante a
retomada, o GET devolveu o estado anterior antes de liberar o transporte Gemini.
Durante a abertura, as consultas ao novo ID, a um ID inexistente e a outro
pedido concluído terminaram antes de liberar a escrita bloqueada no GitHub.
Os dez testes dos simuladores e o checklist da entrega passaram.
