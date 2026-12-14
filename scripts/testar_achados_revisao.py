"""Usa os serviços Nimbus configurados (por padrão, sistemas em 8100 e MCP em 8765).

O teste simula as respostas do Gemini. O reset dos sistemas ao iniciar e ao
encerrar restaura os acessos iniciais e apaga o registro de chamadas.
Execute-o quando o estado de testes manuais puder ser descartado.
"""

import asyncio
from contextlib import ExitStack
import json
import logging
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import httpx
from google.genai import _api_client, errors
from tenacity import wait_exponential_jitter

from esteira.api import app
from esteira.config import RAIZ, SISTEMAS_URL
from esteira.repositorio import Repositorio
from esteira.servico import Servico
from esteira.sistemas import _http, github


async def executar(pasta: Path):
    repo = Repositorio(pasta / "pedidos.db")
    log_mcp = RAIZ / "var" / "diretorio-consultas.log"
    inicio_log = log_mcp.stat().st_size if log_mcp.exists() else 0
    sessoes = pasta / "sessoes.db"
    app.state.servico = Servico(repo, sessoes)
    respostas = []
    instrucoes = []

    async def transporte_gemini(cliente, requisicao, *args, **kwargs):
        instrucoes.append(str(requisicao.data["systemInstruction"]))
        resposta = respostas.pop(0)
        if isinstance(resposta, int):
            classe = errors.ClientError if resposta == 429 else errors.ServerError
            status = "RESOURCE_EXHAUSTED" if resposta == 429 else "UNAVAILABLE"
            raise classe(resposta, {"error": {"status": status, "message": "ensaio"}})
        conteudo = {"role": "model", "parts": [{"text": json.dumps(resposta)}]}
        return _api_client.HttpResponse({}, [json.dumps({
            "candidates": [{"content": conteudo, "finishReason": "STOP"}],
        })])

    rodrigo = dict(tipo="admissao", pessoa="Rodrigo Salles", cargo="analista-de-produto", nivel="pleno")
    tiago = dict(tipo="admissao", pessoa="Tiago Prado", cargo="engenheiro-de-software",
                 nivel="senior", time="plataforma")
    async with httpx.AsyncClient(base_url=SISTEMAS_URL) as admin, httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://api"
    ) as api:
        async def abrir(texto):
            r = await api.post("/pedidos", json={"texto": texto})
            assert r.status_code == 201
            return r.json()

        async def responder(pedido, resposta):
            r = await api.post(f"/pedidos/{pedido['pedido_id']}/respostas", json={
                "pendencia_id": pedido["pendencia"]["id"], "resposta": resposta,
            })
            assert r.status_code == 200
            return r.json()

        async def falhas(sistema, quantidade):
            (await admin.post("/admin/falhas", json={
                sistema: {"modo": "indisponivel", "vezes": quantidade},
            })).raise_for_status()

        try:
            (await admin.post("/admin/reset")).raise_for_status()
            with ExitStack() as ajustes:
                ajustes.enter_context(patch.object(_api_client.BaseApiClient, "_async_request_once", transporte_gemini))
                ajustes.enter_context(patch.object(wait_exponential_jitter, "__call__", return_value=0))
                ajustes.enter_context(patch.object(_http, "asyncio", SimpleNamespace(sleep=lambda _: asyncio.sleep(0))))
                respostas.extend([429, 429, rodrigo])
                inicial = await abrir("Admissão de Rodrigo Salles como analista de produto pleno.")
                for codigo in (429, 503):
                    respostas.extend([codigo] * 6)
                    espera = await responder(inicial, {"texto": "Time de Dados"})
                    assert espera == inicial, espera
                    assert not respostas
                    await app.state.servico.fechar()
                    app.state.servico = Servico(repo, sessoes)
                respostas.extend([429, 429, dict(rodrigo, time="dados")])
                interpretando = asyncio.Event()
                continuar = asyncio.Event()

                async def gemini_em_espera(*args, **kwargs):
                    interpretando.set()
                    await continuar.wait()
                    return await transporte_gemini(*args, **kwargs)

                with patch.object(_api_client.BaseApiClient, "_async_request_once", gemini_em_espera):
                    async with asyncio.TaskGroup() as grupo:
                        retomada = grupo.create_task(responder(inicial, {"texto": "Confirmo Dados"}))
                        await asyncio.wait_for(interpretando.wait(), timeout=30)
                        leitura = await asyncio.wait_for(api.get(f"/pedidos/{inicial['pedido_id']}"), 2)
                        assert leitura.status_code == 200 and leitura.json() == inicial
                        continuar.set()
                pronto = retomada.result()
                assert (await api.get(f"/pedidos/{pronto['pedido_id']}")).json() == pronto
                assert pronto["situacao"] == "concluido", pronto
                assert all(t in instrucoes[-1] for t in ("Rodrigo", "Time de Dados", "Confirmo Dados"))
                etapas = [e["etapa"] for e in repo.trilha(inicial["pedido_id"])]
                assert etapas.count("pendencia_reaberta") == 2 and "falha" not in etapas

                await falhas("github", 12)
                respostas.append(dict(rodrigo, pessoa="Carla Mendes", cargo="engenheiro-de-software", time="risco"))
                inicio_github = asyncio.Event()
                liberar_github = asyncio.Event()
                criar_membro = github.criar

                async def aguardar_github(*args):
                    inicio_github.set()
                    await liberar_github.wait()
                    await criar_membro(*args)

                with patch.object(github, "criar", aguardar_github):
                    async with asyncio.TaskGroup() as grupo:
                        abertura = grupo.create_task(abrir("Admissão da Carla Mendes."))
                        await asyncio.wait_for(inicio_github.wait(), timeout=30)
                        with repo.conectar() as con:
                            pid = con.execute("SELECT id FROM pedidos WHERE texto=?",
                                              ("Admissão da Carla Mendes.",)).fetchone()[0]
                        async with asyncio.timeout(2):
                            assert (await api.get(f"/pedidos/{pid}")).status_code == 404
                            assert repo.trilha(pid)
                            assert (await api.get(f"/pedidos/{pid}/trilha")).status_code == 404
                            assert (await api.get("/pedidos/ausente")).status_code == 404
                            assert (await api.get(f"/pedidos/{pronto['pedido_id']}")).json() == pronto
                        liberar_github.set()
                carla = abertura.result()
                assert (await api.get(f"/pedidos/{pid}")).json() == carla
                trilha = await api.get(f"/pedidos/{pid}/trilha")
                assert trilha.status_code == 200 and trilha.json() == repo.trilha(pid)
                etapas = [e["etapa"] for e in repo.trilha(carla["pedido_id"])]
                assert carla["situacao"] == "concluido" and "erro_adk" in etapas and "falha" not in etapas

                respostas.append(tiago)
                espera = await abrir("Admissão do Tiago Prado.")
                pid = espera["pedido_id"]
                assert (await api.get(f"/pedidos/{pid}")).json() == espera
                assert espera["pendencia"]["gestor"] and espera["pendencia"]["acessos_sensiveis"]
                await falhas("nuvem", 12)
                assert (await responder(espera, {"aprovado": True}))["situacao"] == "concluido"
                etapas = [e["etapa"] for e in repo.trilha(pid)]
                assert etapas.count("decisao_gestor") == 1 and "erro_adk" in etapas and "falha" not in etapas

                respostas.append(dict(tiago, pessoa="Beatriz Nunes"))
                with patch.object(github, "criar", side_effect=ValueError("Erro terminal de ensaio")):
                    falhou = await abrir("Admissão da Beatriz Nunes.")
                assert falhou["situacao"] == "falhou" and falhou["pendencia"] is None
                assert [e["etapa"] for e in repo.trilha(falhou["pedido_id"])].count("falha") == 1
                for corpo in (b"", b"null", b"{}", b"{"):
                    for alvo, esperado in (("inexistente", 404), (pid, 422)):
                        r = await api.post(f"/pedidos/{alvo}/respostas", content=corpo,
                                           headers={"Content-Type": "application/json"})
                        assert r.status_code == esperado, (alvo, corpo, r.status_code)
                for alvo, esperado in (("inexistente", 404), (pid, 400)):
                    r = await api.post(f"/pedidos/{alvo}/respostas", content=b"\xff",
                                       headers={"Content-Type": "application/json"})
                    assert r.status_code == esperado
                assert not respostas
                with log_mcp.open("rb") as registro:
                    registro.seek(inicio_log)
                    consultas = registro.read().decode("utf-8")
                assert 'consultar_time {"nome_ou_id": ""}' not in consultas
                assert consultas.count("listar_cargos ") == consultas.count("listar_times ")
                print("OK: modelo 429/503, reabertura e reinicio, retry dos ramos, decisao unica e contrato")
        finally:
            await app.state.servico.fechar()
            (await admin.post("/admin/reset")).raise_for_status()


if __name__ == "__main__":
    logging.disable(logging.CRITICAL)
    with TemporaryDirectory() as pasta:
        asyncio.run(executar(Path(pasta)))
