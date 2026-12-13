import asyncio
from collections.abc import Callable

from esteira.sistemas._http import ClienteHTTP


async def listar(http: ClienteHTTP, email: str):
    resultado = await http.consultar(
        "nuvem", "/nuvem/papeis", params={"email": email}
    )
    atribuicoes = resultado["atribuicoes"]
    if any(a["email"] != email for a in atribuicoes):
        raise RuntimeError("A consulta de nuvem retornou atribuicoes de terceiros.")
    return atribuicoes


async def criar(http: ClienteHTTP, email: str, papel: str):
    async def ja_existe():
        return any(a["papel"] == papel for a in await listar(http, email))

    await http.executar_com_retentativa(
        "nuvem", "POST", "/nuvem/papeis",
        json={"email": email, "papel": papel}, aceitos=(201,), antes=ja_existe,
    )


async def revogar(http: ClienteHTTP, email: str, ao_remover: Callable[[str], None] | None = None):
    async def remover(atribuicao):
        await http.executar_com_retentativa(
            "nuvem", "DELETE", f"/nuvem/papeis/{atribuicao['id']}", aceitos=(204, 404)
        )
        if ao_remover is not None:
            ao_remover(atribuicao["papel"])

    while True:
        atribuicoes = await listar(http, email)
        if not atribuicoes:
            return
        async with asyncio.TaskGroup() as grupo:
            for atribuicao in atribuicoes:
                grupo.create_task(remover(atribuicao))
