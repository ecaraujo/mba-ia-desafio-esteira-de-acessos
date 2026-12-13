## Implementação e aceite

- [x] A1 Recuperar a mesma pendência após 429/503 na reinterpretação e testar o reenvio.
- [x] A2 Separar erros intermediários e terminais e testar a retentativa do nó.
- [x] B1 Validar o comando do README para specs vigentes.
- [x] B2 Localizar as garantias no código e documentar as decisões de arquitetura.
- [x] B3 Conferir os comandos de preparação e execução para bash e PowerShell.
- [x] C1 Registrar uma decisão humana por aprovação mesmo com retentativa.
- [x] C2 Validar a pendência pelo schema público.
- [x] C3 Definir o que um GET observa durante o processamento.
- [x] C4 Eliminar consultas MCP vazias e redundantes.
- [x] C5 Garantir 404 para pedido inexistente inclusive com corpo inválido.
- [x] [Revisão] Executar o fluxo integrado, checklist e validação estrita e arquivar.

## Evidências

- O ensaio em `scripts/testar_achados_revisao.py` usou o ADK e SQLite com transporte Gemini simulado. Seis respostas 429 ou 503 reabriram a mesma pendência do RH. Após reiniciar o serviço, o reenvio preservou o histórico e concluiu.
- Doze falhas no GitHub forçaram a repetição do nó sem falha terminal. O GET concorrente aguardou a conclusão. Doze falhas na nuvem após a aprovação deixaram exatamente uma decisão do gestor na trilha. Um erro terminal em ramo irmão fechou a pendência.
- O ensaio conferiu o objeto de aprovação, o 404 com corpo inválido e o log MCP. O README contém os caminhos de execução para bash e PowerShell. A execução integrada ocorreu em Windows.
- Os onze passos de `scripts/fluxo_avaliador.py` passaram com Gemini real, incluindo sobreposição de escritas e ausência de efeitos duplicados. Passaram também o checklist do passo 12, os dez testes dos simuladores e a validação estrita do OpenSpec.
