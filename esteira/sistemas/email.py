from esteira.sistemas._http import ClienteHTTP


async def criar(http: ClienteHTTP, email: str):
    await http.executar_com_retentativa(
        "email", "POST", "/email/contas", json={"email": email}, aceitos=(201, 409)
    )


async def revogar(http: ClienteHTTP, email: str):
    contas = await http.consultar("email", "/email/contas")
    existia = email in contas["contas"]
    if existia:
        await http.executar_com_retentativa(
            "email", "DELETE", f"/email/contas/{email}", aceitos=(204, 404)
        )
    final = await http.consultar("email", "/email/contas")
    if email in final["contas"]:
        raise RuntimeError(f"Conta ainda ativa: {email}")
    return existia
