"""Cenarios reais dos clientes; requer nimbus-sistemas em localhost:8100."""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import httpx

from esteira.config import SISTEMAS_URL
from esteira.sistemas import chat, email, github, nuvem
from esteira.sistemas._http import ClienteHTTP


async def executar():
    pessoa = "ensaio.clientes@nimbus.dev"
    trilha = []
    async with httpx.AsyncClient(base_url=SISTEMAS_URL) as admin:
        async def preparar(falhas):
            (await admin.post("/admin/reset")).raise_for_status()
            (await admin.post("/admin/falhas", json=falhas)).raise_for_status()

        async def registro():
            resposta = await admin.get("/admin/registro")
            resposta.raise_for_status()
            itens = resposta.json()
            assert not any(i["efeito"] == "duplicado" for i in itens)
            return itens

        async with ClienteHTTP(trilha.append) as http:
            try:
                await preparar({"github": {"modo": "indisponivel", "vezes": 2}})
                await github.criar(http, pessoa, "risco")
                itens = [i for i in await registro() if i["operacao"] == "adicionar_membro"]
                assert [i["status"] for i in itens] == [503, 503, 200]
                antes = (await admin.get("/admin/estado", params={"email": pessoa})).json()
                await github.criar(http, pessoa, "risco")
                depois = (await admin.get("/admin/estado", params={"email": pessoa})).json()
                assert antes == depois
                print("GitHub: terceira tentativa e repeticao OK")

                await preparar({"email": {"modo": "grava_e_falha", "vezes": 1}})
                await email.criar(http, pessoa)
                assert [i["efeito"] for i in await registro()] == ["criado", "ja_existia"]
                await email.revogar(http, pessoa)
                print("E-mail: grava_e_falha e revogacao OK")

                await preparar({"chat": {"modo": "grava_e_falha", "vezes": 1}})
                await chat.criar(http, pessoa, "geral", "ensaio")
                await chat.criar(http, pessoa, "geral", "ensaio")
                registros = await http.consultar("chat", "/chat/canais/geral/membros")
                assert len([r for r in registros["registros"] if r["email"] == pessoa]) == 1
                await registro()
                await chat.revogar(http, pessoa, "geral")
                print("Chat: chave estavel sem duplicado OK")

                await preparar({"nuvem": {"modo": "grava_e_falha", "vezes": 1}})
                await nuvem.criar(http, pessoa, "leitura-basica")
                await nuvem.criar(http, pessoa, "leitura-basica")
                assert len(await nuvem.listar(http, pessoa)) == 1
                await registro()
                await nuvem.revogar(http, pessoa)
                assert await nuvem.listar(http, pessoa) == []
                print("Nuvem: reconciliacao antes de repetir e revogacao OK")
            finally:
                (await admin.post("/admin/falhas", json={
                    s: {"modo": "nenhum"} for s in ("email", "github", "chat", "nuvem")
                })).raise_for_status()
                (await admin.post("/admin/reset")).raise_for_status()
    assert any(i["status"] == 503 for i in trilha)
    assert any(i["status"] == 504 for i in trilha)
    print(f"CLIENTES: OK; {len(trilha)} tentativas auditadas")


if __name__ == "__main__":
    asyncio.run(executar())
