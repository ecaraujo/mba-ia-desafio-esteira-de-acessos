from esteira.sistemas._http import ClienteHTTP


async def criar(http: ClienteHTTP, email: str, time: str):
    await http.executar_com_retentativa(
        "github", "PUT", f"/github/times/{time}/membros/{email}"
    )


async def revogar(http: ClienteHTTP, email: str, time: str):
    caminho = f"/github/times/{time}/membros"
    membros = await http.consultar("github", caminho)
    existia = email in membros["membros"]
    if existia:
        await http.executar_com_retentativa(
            "github", "DELETE", f"{caminho}/{email}", aceitos=(204,)
        )
    final = await http.consultar("github", caminho)
    if email in final["membros"]:
        raise RuntimeError(f"Membro ainda ativo no GitHub: {email}/{time}")
    return existia
