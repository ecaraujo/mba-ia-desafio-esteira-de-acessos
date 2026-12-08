import asyncio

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


async def revogar(http: ClienteHTTP, email: str):
    for _ in range(10):
        atribuicoes = await listar(http, email)
        if not atribuicoes:
            return
        await asyncio.gather(*(
            http.executar_com_retentativa(
                "nuvem", "DELETE", f"/nuvem/papeis/{a['id']}", aceitos=(204, 404)
            ) for a in atribuicoes
        ))
    raise RuntimeError(f"Atribuicoes ainda ativas na nuvem: {email}")
