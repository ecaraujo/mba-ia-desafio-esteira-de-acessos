## Decisions

Após esgotar as retentativas de interpretação de uma resposta do RH, reabrir a mesma pendência em SQLite. O ADK já consumiu o interrupt, por isso o próximo envio inicia outra invocação na mesma sessão com o texto original e o histórico do RH. Permitir essa recuperação somente antes da política ou revogação. Aprovações seguem o interrupt original.

O plugin audita eventos de erro durante a execução. Apenas o desfecho do runner determina a falha terminal, fechando a pendência na mesma transação. O GET de pedido aguarda a execução em andamento. Registrar a decisão humana antes do nó de provisionamento com retentativa.

## Verification

Exercitar falhas transitórias, reenvio após reinício, erro terminal com aprovação aberta, consultas sem time e respostas inválidas. Executar também o roteiro de avaliação com serviços reais.
