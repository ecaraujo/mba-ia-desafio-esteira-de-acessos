# aprovacao-de-sensiveis Specification

## Purpose

Garante que acessos sensíveis só sejam criados após a aprovação do gestor do time, sem atrasar os demais acessos e sobrevivendo a reinício da API durante a espera.

## Requirements

### Requirement: Pendência de aprovação dirigida ao gestor
Quando a lista calculada tem acessos sensíveis, o sistema SHALL abrir uma pendência do tipo `aprovacao` que identifica o gestor do time (nome e e-mail, obtidos pelo MCP) e lista os acessos sensíveis em questão.

#### Scenario: Beatriz em Plataforma sênior
- **WHEN** o RH envia "Admissão da Beatriz Nunes, engenheira de software sênior no time de Plataforma, entra dia 01/04."
- **THEN** a resposta tem situação `aguardando_resposta` e pendência `aprovacao` que identifica Sofia Arantes e lista GitHub `infraestrutura` e nuvem `deploy-producao`

### Requirement: Não sensíveis criados antes da decisão
Os acessos não sensíveis SHALL estar criados quando a API devolve a pendência de aprovação. Os sensíveis MUST NOT existir em nenhum sistema antes da aprovação.

#### Scenario: Estado durante a espera
- **WHEN** a pendência de aprovação da Beatriz é devolvida
- **THEN** `GET /admin/estado?email=beatriz.nunes@nimbus.dev` mostra e-mail, GitHub `plataforma`, canais e papéis não sensíveis, e não mostra GitHub `infraestrutura` nem nuvem `deploy-producao`

### Requirement: Aprovação cria os sensíveis
Com `{"aprovado": true}`, o sistema SHALL criar os acessos sensíveis com as mesmas garantias de efeito único e concluir o pedido.

#### Scenario: Tiago aprovado
- **WHEN** a pendência do Tiago é respondida com `{"aprovado": true}`
- **THEN** o pedido conclui e `nimbus-verificar --pessoa tiago.prado@nimbus.dev --time plataforma --cargo engenheiro-de-software --nivel senior` sai com código 0

### Requirement: Recusa conclui sem os sensíveis
Com `{"aprovado": false}`, o sistema SHALL concluir o pedido com situação `concluido`, sem erro e sem criar os sensíveis.

#### Scenario: Beatriz recusada
- **WHEN** a pendência da Beatriz é respondida com `{"aprovado": false}`
- **THEN** o pedido conclui e `nimbus-verificar ... --sem-sensiveis` sai com código 0

### Requirement: Espera sobrevive ao reinício da API
Enquanto o pedido espera uma resposta humana, o estado do pedido, a pendência e a trilha SHALL estar persistidos em disco, de modo que, após parar e subir a API com o mesmo comando, o pedido continue de onde parou.

#### Scenario: Reinício com pendência aberta
- **WHEN** a API é parada com Ctrl+C e iniciada de novo enquanto o Tiago aguarda aprovação
- **THEN** `GET /pedidos/{id}` mostra a mesma pendência e a aprovação posterior cria os sensíveis

### Requirement: Resposta repetida é rejeitada
Uma pendência já respondida SHALL deixar de existir; responder de novo com o mesmo `pendencia_id` MUST devolver 409 sem nenhuma chamada nova aos sistemas.

#### Scenario: Segunda aprovação do Tiago
- **WHEN** a mesma resposta `{"aprovado": true}` é enviada de novo
- **THEN** a API responde 409 e `GET /admin/registro` não ganha nenhuma chamada
