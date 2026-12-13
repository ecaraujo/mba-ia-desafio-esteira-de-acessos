# provisionamento-de-acessos Specification

## Purpose

Aplica nos quatro sistemas da Nimbus (e-mail, GitHub, chat, nuvem), em paralelo e com efeito único, a criação ou revogação dos acessos decididos pela política, resistindo a indisponibilidade e a respostas de erro depois de gravar.
## Requirements
### Requirement: Quatro sistemas em paralelo
Numa admissão ou desligamento, o sistema SHALL atender e-mail, GitHub, chat e nuvem em ramos concorrentes e só concluir quando todos terminarem.

#### Scenario: Sobreposição no registro
- **WHEN** a admissão da Carla conclui
- **THEN** `GET /admin/registro` tem chamadas de escrita a sistemas diferentes com intervalos `[inicio, fim]` sobrepostos

#### Scenario: Junção
- **WHEN** um dos sistemas termina antes dos outros
- **THEN** o pedido só passa para `concluido` depois que os quatro terminaram

### Requirement: Retentativa até concluir
Diante de indisponibilidade transitória, erro de rede ou timeout, o sistema SHALL repetir a operação com espera crescente limitada. Na admissão admite-se um limite de tentativas. No desligamento, consultas e remoções SHALL continuar até a recuperação do sistema.

#### Scenario: Chat indisponível três vezes
- **WHEN** o chat responde 503 três vezes na admissão de Renata
- **THEN** o pedido conclui e cada canal dela tem exatamente um registro

#### Scenario: E-mail indisponível no desligamento
- **WHEN** o e-mail responde 503 duas vezes no desligamento de Priscila
- **THEN** o pedido conclui e o verificador de desligamento sai com código 0

#### Scenario: Indisponibilidade prolongada
- **WHEN** uma consulta ou remoção falha mais de trinta vezes consecutivas por indisponibilidade e depois o sistema se recupera
- **THEN** o mesmo pedido conclui e a trilha contém as tentativas com seus resultados

### Requirement: Nenhuma chamada com efeito duplicado
Nenhuma chamada registrada em `GET /admin/registro` SHALL ter efeito `duplicado` por causa da esteira, inclusive durante as retentativas. Criar o repetido e limpar depois MUST NOT ser usado.

#### Scenario: Nuvem grava e falha
- **WHEN** `{"nuvem": {"modo": "grava_e_falha", "vezes": 1}}` está ligado e a Renata é admitida
- **THEN** o consolidado mostra uma atribuição por papel e nenhuma chamada no registro tem efeito `duplicado`

#### Scenario: E-mail já existente após retentativa
- **WHEN** a criação de conta recebe 409 numa retentativa
- **THEN** o sistema trata como concluído com sucesso

#### Scenario: Chat repetido com a mesma chave
- **WHEN** a adição a um canal é repetida após falha
- **THEN** a chamada repetida usa a mesma `Idempotency-Key` e não gera novo registro

#### Scenario: Papel de nuvem já atribuído
- **WHEN** antes de atribuir um papel a consulta `GET /nuvem/papeis?email=` mostra que ele já existe
- **THEN** o sistema não faz o POST

### Requirement: Pedido concluído não repete efeitos
Um pedido concluído SHALL ter criado ou revogado cada acesso uma única vez, independente do número de tentativas, e a retomada após uma pendência MUST NOT refazer escritas já concluídas.

#### Scenario: Retomada depois da aprovação
- **WHEN** o gestor aprova e o workflow retoma
- **THEN** só as escritas dos sensíveis aparecem no registro depois da aprovação

### Requirement: Desligamento sem sobra
No desligamento, o sistema SHALL remover a conta de e-mail, a pessoa de todos os times do GitHub e canais da política, e todas as atribuições de nuvem dela, inclusive sensíveis. 404 de e-mail ou nuvem e `nao_encontrado` MUST ser tratados como já revogado.

#### Scenario: Marcos desligado
- **WHEN** o RH envia "Desligamento do Marcos Vieira, último dia 30/04."
- **THEN** o pedido conclui e `nimbus-verificar --pessoa marcos.vieira@nimbus.dev --desligado` sai com código 0

### Requirement: Desligamento não afeta terceiros
O desligamento SHALL atuar apenas sobre recursos do e-mail da pessoa desligada: remoções por e-mail no GitHub e chat, e na nuvem só ids de atribuições cujo e-mail é o da pessoa.

#### Scenario: Priscila intacta
- **WHEN** o Marcos é desligado
- **THEN** `GET /admin/estado?email=priscila.alencar@nimbus.dev` continua com todos os acessos dela

### Requirement: Registro das remoções confirmadas
O pedido SHALL registrar cada acesso efetivamente revogado uma única vez assim que sua remoção for confirmada, inclusive enquanto outras remoções do mesmo ramo aguardam o sistema.

#### Scenario: Progresso parcial de um ramo
- **WHEN** um canal já foi removido e outro ainda aguarda a recuperação do chat
- **THEN** o primeiro já consta em `acessos.revogados` e ao final ambos constam exatamente uma vez

#### Scenario: Remoção aplicada antes do erro
- **WHEN** o sistema remove um vínculo da pessoa e responde 504
- **THEN** a revogação confirmada consta uma vez no resumo e a trilha preserva o erro recebido
