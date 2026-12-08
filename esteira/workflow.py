from google.adk.agents.context import Context
from google.adk.workflow import node

from esteira.politica import calcular_acessos, separar_sensiveis


@node
async def calcular_politica(ctx: Context):
    pedido = ctx.state["pedido"]
    comuns, sensiveis = separar_sensiveis(
        calcular_acessos(pedido["time"], pedido["nivel"])
    )
    ctx.state["comuns"] = comuns
    ctx.state["sensiveis"] = sensiveis
    return {"comuns": comuns, "sensiveis": sensiveis}
