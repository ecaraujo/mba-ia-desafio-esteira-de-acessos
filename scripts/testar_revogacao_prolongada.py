"""Regressão do desligamento. Requer simuladores exclusivos e Gemini configurado."""

import asyncio
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import httpx

from esteira.config import SISTEMAS_URL
from esteira.repositorio import Repositorio
from esteira.servico import Servico
from esteira.sistemas import _http


async def executar(pasta: Path):
    repo = Repositorio(pasta / "pedidos.db")
    servico = Servico(repo, pasta / "sessoes.db")
    async with httpx.AsyncClient(base_url=SISTEMAS_URL) as admin:
        async def estado(pessoa):
            resposta = await admin.get("/admin/estado", params={"email": pessoa + "@nimbus.dev"})
            resposta.raise_for_status()
            return resposta.json()

        try:
            (await admin.post("/admin/reset")).raise_for_status()
            marcos = await estado("marcos.vieira")
            priscila = await estado("priscila.alencar")
            esperados = {("email", "conta")}
            esperados.update(("github", time) for time in marcos["times_github"])
            esperados.update(("chat", canal["canal"]) for canal in marcos["canais"])
            esperados.update(("nuvem", papel["papel"]) for papel in marcos["papeis_nuvem"])
            canais = len(marcos["canais"])
            assert canais >= 2
            (await admin.post("/admin/falhas", json={
                "email": {"modo": "indisponivel", "vezes": 31},
                "chat": {"modo": "lento", "vezes": 1, "ms": 6000},
                "nuvem": {"modo": "grava_e_falha", "vezes": 1},
            })).raise_for_status()

            async def espera_curta(_segundos):
                await asyncio.sleep(0.01)

            # Acelera somente o backoff HTTP, preservando as chamadas e o grafo reais.
            with patch.object(_http, "asyncio", SimpleNamespace(sleep=espera_curta)):
                async with asyncio.TaskGroup() as grupo:
                    tarefa = grupo.create_task(servico.abrir("Desligamento do Marcos Vieira."))
                    parcial = False
                    while not tarefa.done():
                        await asyncio.sleep(0.2)
                        with repo.conectar() as con:
                            linha = con.execute("SELECT id FROM pedidos").fetchone()
                        if linha:
                            revogados = repo.obter(linha[0])["acessos"]["revogados"]
                            if 0 < sum(a["sistema"] == "chat" for a in revogados) < canais:
                                parcial = True
            pedido = tarefa.result()
            assert pedido["situacao"] == "concluido", pedido["situacao"]
            assert parcial, "Nenhum canal registrado enquanto o canal lento estava pendente"
            revogados = pedido["acessos"]["revogados"]
            assert len(revogados) == len(esperados)
            assert {(a["sistema"], a["recurso"]) for a in revogados} == esperados
            assert await estado("marcos.vieira") == {
                "email": False, "times_github": [], "canais": [], "papeis_nuvem": [],
            }
            assert await estado("priscila.alencar") == priscila
            chamadas = [e["detalhe"] for e in repo.trilha(pedido["pedido_id"])
                        if e["etapa"] == "chamada_sistema"]
            email = [c for c in chamadas if c["sistema"] == "email" and c["operacao"] == "DELETE"]
            assert [c["status"] for c in email] == [503] * 31 + [204]
            assert [c["tentativa"] for c in email] == list(range(1, 33))
            assert any(c["sistema"] == "nuvem" and c["status"] == 504 for c in chamadas)
            registro = await admin.get("/admin/registro")
            registro.raise_for_status()
            assert all(c["efeito"] != "duplicado" for c in registro.json())
            print("OK: 31 falhas, progresso parcial, 504 e isolamento de terceiros")
        finally:
            await servico.fechar()
            (await admin.post("/admin/reset")).raise_for_status()


if __name__ == "__main__":
    with TemporaryDirectory() as pasta:
        asyncio.run(asyncio.wait_for(executar(Path(pasta)), timeout=180))
