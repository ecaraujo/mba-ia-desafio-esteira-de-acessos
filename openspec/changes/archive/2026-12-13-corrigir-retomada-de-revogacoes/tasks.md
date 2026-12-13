## 1. Planejamento

- [x] 1.1 Validar a proposta e os cenários com OpenSpec estrito.

## 2. Implementação e revisão

- [x] 2.1 Aplicar retentativas por operação e persistência por recurso. Exercitar indisponibilidade superior a 30 tentativas e progresso parcial.
- [x] 2.2 [Revisão] Conferir estado final, isolamento, ausência de duplicados, contrato e documentação contra o enunciado.

## Evidências

- `scripts/testar_revogacao_prolongada.py` passou com Gemini e os simuladores. O e-mail exigiu 32 tentativas. Os canais já removidos apareceram no pedido durante a espera de outro canal. O 504 da nuvem ficou na trilha, o resumo correspondeu aos acessos iniciais de Marcos e Priscila permaneceu intacta. O teste encurta apenas a espera entre tentativas HTTP.
- Em ensaio isolado do cliente, uma consulta retornou sucesso após 1.100 respostas 503. Um 403 encerrou na primeira tentativa e a admissão manteve o limite de dez.
- Os 11 passos de `scripts/fluxo_avaliador.py`, o checklist do passo 12 e os dez testes dos simuladores passaram.
