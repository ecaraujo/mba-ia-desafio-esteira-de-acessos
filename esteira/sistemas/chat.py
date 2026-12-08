import hashlib

from esteira.sistemas._http import ClienteHTTP


async def criar(http: ClienteHTTP, email: str, canal: str, pedido_id: str):
    chave = hashlib.sha256(f"{pedido_id}:{canal}:{email}".encode()).hexdigest()
    await http.executar_com_retentativa(
        "chat", "POST", f"/chat/canais/{canal}/membros",
        json={"email": email}, headers={"Idempotency-Key": chave}, aceitos=(200, 201),
    )


async def revogar(http: ClienteHTTP, email: str, canal: str):
    caminho = f"/chat/canais/{canal}/membros"
    membros = await http.consultar("chat", caminho)
    existia = any(r["email"] == email for r in membros["registros"])
    if existia:
        await http.executar_com_retentativa(
            "chat", "DELETE", f"{caminho}/{email}", aceitos=(204,)
        )
    final = await http.consultar("chat", caminho)
    if any(r["email"] == email for r in final["registros"]):
        raise RuntimeError(f"Membro ainda ativo no chat: {email}/{canal}")
    return existia
