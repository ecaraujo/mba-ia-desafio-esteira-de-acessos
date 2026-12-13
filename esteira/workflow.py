import asyncio

from google.adk.agents.context import Context
from google.adk.events import RequestInput
from google.adk.workflow import START, JoinNode, RetryConfig, Workflow, node

from esteira import diretorio
from esteira.agente import criar_agente
from esteira.email import derivar_email
from esteira.modelos import Pedido, PedidoExtraido, RespostaGestor, RespostaRH
from esteira.politica import Acesso, Sistema, calcular_acessos, separar_sensiveis, universo_revogacao
from esteira.repositorio import Repositorio
from esteira.sistemas import chat, email, github, nuvem
from esteira.sistemas._http import ClienteHTTP


def construir_workflow(repositorio: Repositorio) -> Workflow:
    def registrar(ctx: Context, etapa: str, detalhe):
        repositorio.registrar(ctx.session.id, etapa, detalhe)

    @node
    async def preparar_catalogo(ctx: Context):
        times, cargos = await asyncio.gather(
            diretorio.listar_times(), diretorio.listar_cargos()
        )
        ctx.state["catalogo"] = {
            "times": [{"id": t["id"], "nome": t["nome"]} for t in times["times"]],
            **cargos,
        }
        return "catalogo carregado pelo MCP"

    interpretar = criar_agente()

    @node
    async def registrar_extracao(ctx: Context):
        extraido = PedidoExtraido.model_validate(ctx.state["extracao"])
        pedido = Pedido.model_validate({
            k: getattr(extraido, k) for k in Pedido.model_fields
        }).model_dump()
        ctx.state["pedido"] = pedido
        repositorio.atualizar(ctx.session.id, pedido=pedido)
        registrar(ctx, "pedido_estruturado", extraido.model_dump())
        return pedido

    @node
    async def validar(ctx: Context):
        pedido = ctx.state["pedido"]
        problemas = []
        if not pedido["tipo"]:
            problemas.append("O pedido e de admissao ou desligamento?")
        if not pedido["pessoa"] or len(pedido["pessoa"].split()) < 2:
            problemas.append("Qual e o nome completo da pessoa?")
        if not problemas and pedido["tipo"] == "desligamento":
            colaborador = await diretorio.consultar_colaborador(pedido["pessoa"])
            if not colaborador["encontrado"]:
                problemas.append(f"Colaborador {pedido['pessoa']} nao encontrado. Qual o nome correto?")
            else:
                ctx.state["email"] = colaborador["email"]
        elif not problemas:
            time = await diretorio.consultar_time(pedido["time"]) if pedido["time"] else None
            cargos = ctx.state["catalogo"]
            if not time or not time["encontrado"]:
                citado = ctx.state["extracao"].get("time_citado")
                problemas.append(f"Qual e o time valido de {pedido['pessoa']}?"
                                 + (f" {citado} nao existe no diretorio." if citado else ""))
            else:
                ctx.state["gestor"] = time["gestor"]
            if pedido["cargo"] not in {c["id"] for c in cargos["cargos"]}:
                problemas.append("Qual e o cargo valido no diretorio?")
            if pedido["nivel"] not in cargos["niveis"]:
                problemas.append("Qual e o nivel valido no diretorio?")
            if not problemas:
                ctx.state["email"] = derivar_email(pedido["pessoa"])
        if problemas:
            ctx.state["pergunta"] = " ".join(problemas)
            ctx.route = "incompleto"
        else:
            ctx.route = pedido["tipo"]
        return {"problemas": problemas}

    @node
    async def perguntar_rh(ctx: Context):
        return RequestInput(
            message=ctx.state["pergunta"], payload={"tipo": "dado_faltante"},
            response_schema=RespostaRH,
        )

    @node
    async def registrar_resposta(ctx: Context, node_input):
        resposta = RespostaRH.model_validate(node_input).model_dump()
        ctx.state["historico"] = [
            *ctx.state.get("historico", []),
            {"pergunta": ctx.state["pergunta"], "resposta": resposta["texto"]},
        ]
        registrar(ctx, "resposta_rh", resposta)
        return resposta

    @node
    async def calcular_politica(ctx: Context):
        pedido = ctx.state["pedido"]
        acessos = calcular_acessos(pedido["time"], pedido["nivel"])
        comuns, sensiveis = separar_sensiveis(acessos)
        ctx.state["comuns"] = comuns
        ctx.state["sensiveis"] = sensiveis
        registrar(ctx, "politica", {"acessos": acessos, "sensiveis": sensiveis})
        return acessos

    async def provisionar(ctx: Context, acessos: list[Acesso]):
        pedido_id = ctx.session.id
        endereco = ctx.state["email"]
        async with ClienteHTTP(
            lambda detalhe: registrar(ctx, "chamada_sistema", detalhe)
        ) as http:
            async def criar(acesso: Acesso):
                sistema, recurso = acesso["sistema"], acesso["recurso"]
                if sistema == "email":
                    await email.criar(http, endereco)
                elif sistema == "github":
                    await github.criar(http, endereco, recurso)
                elif sistema == "chat":
                    await chat.criar(http, endereco, recurso, pedido_id)
                elif sistema == "nuvem":
                    await nuvem.criar(http, endereco, recurso)
                else:
                    raise ValueError(f"Sistema desconhecido: {sistema}")
                repositorio.adicionar_acesso(pedido_id, "criados", acesso)

            async with asyncio.TaskGroup() as grupo:
                for acesso in acessos:
                    grupo.create_task(criar(acesso))
        return acessos

    repeticao = RetryConfig(max_attempts=3, initial_delay=.5, max_delay=8)

    def ramo_provisionamento(sistema: str):
        async def executar(ctx: Context):
            return await provisionar(ctx, [
                a for a in ctx.state["comuns"] if a["sistema"] == sistema
            ])

        return node(executar, name=f"prov_{sistema}", retry_config=repeticao)

    @node
    async def pedir_aprovacao(ctx: Context):
        if not ctx.state["sensiveis"]:
            return {"aprovado": False, "dispensada": True}
        return RequestInput(
            message="O gestor aprova os acessos sensiveis?",
            payload={"tipo": "aprovacao", "gestor": ctx.state["gestor"],
                     "acessos_sensiveis": ctx.state["sensiveis"]},
            response_schema=RespostaGestor,
        )

    @node
    async def registrar_decisao(ctx: Context, node_input):
        if node_input.get("dispensada"):
            return {"aprovado": False}
        decisao = RespostaGestor.model_validate(node_input)
        registrar(ctx, "decisao_gestor", {
            "gestor": ctx.state["gestor"], "aprovado": decisao.aprovado,
        })
        return decisao.model_dump()

    @node(retry_config=repeticao)
    async def prov_sensiveis(ctx: Context, node_input):
        if node_input["aprovado"]:
            return await provisionar(ctx, ctx.state["sensiveis"])
        return []

    @node
    async def calcular_revogacao(ctx: Context):
        ctx.state["revogacao"] = universo_revogacao()
        registrar(ctx, "revogacao", ctx.state["revogacao"])
        return ctx.state["revogacao"]

    def ramo_revogacao(sistema: Sistema):
        async def executar(ctx: Context):
            endereco = ctx.state["email"]
            acessos = [a for a in ctx.state["revogacao"] if a["sistema"] == sistema]
            removidos = []

            def registrar_remocao(recurso: str):
                acesso = Acesso(sistema=sistema, recurso=recurso)
                repositorio.adicionar_acesso(ctx.session.id, "revogados", acesso)
                if acesso not in removidos:
                    removidos.append(acesso)

            async with ClienteHTTP(
                lambda detalhe: registrar(ctx, "chamada_sistema", detalhe),
                limite_tentativas=None,
            ) as http:
                if sistema == "nuvem":
                    await nuvem.revogar(http, endereco, registrar_remocao)
                elif sistema == "email":
                    if await email.revogar(http, endereco):
                        registrar_remocao("conta")
                else:
                    revogar = github.revogar if sistema == "github" else chat.revogar

                    async def remover(recurso: str):
                        if await revogar(http, endereco, recurso):
                            registrar_remocao(recurso)

                    async with asyncio.TaskGroup() as grupo:
                        for acesso in acessos:
                            grupo.create_task(remover(acesso["recurso"]))
            return removidos

        return node(executar, name=f"rev_{sistema}")

    @node
    async def concluir(ctx: Context):
        repositorio.atualizar(ctx.session.id, situacao="concluido")
        registrar(ctx, "conclusao", repositorio.obter(ctx.session.id)["acessos"])
        return {"situacao": "concluido"}

    ramos = tuple(ramo_provisionamento(s) for s in ("email", "github", "chat", "nuvem"))
    revogacoes = tuple(ramo_revogacao(s) for s in ("email", "github", "chat", "nuvem"))
    juntar = JoinNode(name="juntar_admissao")
    juntar_revogacao = JoinNode(name="juntar_desligamento")
    return Workflow(
        name="esteira",
        edges=[
            (START, preparar_catalogo, interpretar, registrar_extracao, validar),
            (validar, {"incompleto": perguntar_rh, "admissao": calcular_politica,
                       "desligamento": calcular_revogacao}),
            (perguntar_rh, registrar_resposta, interpretar),
            (calcular_politica, (*ramos, pedir_aprovacao)),
            (pedir_aprovacao, registrar_decisao, prov_sensiveis),
            ((*ramos, prov_sensiveis), juntar, concluir),
            (calcular_revogacao, revogacoes),
            (revogacoes, juntar_revogacao, concluir),
        ],
    )
