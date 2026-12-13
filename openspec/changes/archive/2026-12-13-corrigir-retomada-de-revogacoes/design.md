## Context

O ramo de revogação atual recomeça depois de dez falhas HTTP. Uma nova leitura pode encontrar ausente um vínculo removido pela tentativa anterior.

## Goals

Preservar a evidência de cada remoção e concluir o pedido após a recuperação do sistema, inclusive quando a consulta de confirmação demora a responder.

## Decisions

- Configurar retentativas no cliente que pertence ao ramo de desligamento. Repetir a operação HTTP individual com espera exponencial limitada e jitter. Isso preserva a observação inicial do vínculo e permite cancelar a tarefa durante a espera.
- Gravar o par sistema/recurso no repositório do pedido ao confirmar a remoção individual. Na nuvem, usar os IDs devolvidos pela consulta filtrada por e-mail. A junção continua aguardando os quatro ramos.
- Usar o mesmo registro de tentativas na trilha para acompanhar um sistema fora do ar.

## Risks / Trade-offs

Uma indisponibilidade permanente mantém a execução aguardando. Essa é uma consequência da garantia de conclusão após recuperação. Erros de contrato continuam visíveis como falhas.
