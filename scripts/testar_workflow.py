"""Cenarios do grupo 6 diretamente no Runner, com servicos e modelo reais."""

import asyncio
from datetime import datetime
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from google.adk.apps import App
from google.adk.runners import Runner
from google.adk.sessions.sqlite_session_service import SqliteSessionService
from google.genai import types
import httpx

from esteira.config import SISTEMAS_URL
from esteira.repositorio import Repositorio
from esteira.workflow import construir_workflow


def verificar(pessoa, *argumentos):
    subprocess.run([
        sys.executable, "-m", "nimbus.verificar", "--pessoa",
        f"{pessoa}@nimbus.dev", *argumentos,
    ], check=True)


def sobrepostos(registro):
    escritas = [i for i in registro if i["operacao"] not in
                ("listar_contas", "listar_membros", "listar_atribuicoes")]
    return any(
        a["sistema"] != b["sistema"]
        and datetime.fromisoformat(a["inicio"]) < datetime.fromisoformat(b["fim"])
        and datetime.fromisoformat(b["inicio"]) < datetime.fromisoformat(a["fim"])
        for a in escritas for b in escritas
    )


async def executar(pasta: Path):
    repo = Repositorio(pasta / "esteira.db")
    sessoes = SqliteSessionService(db_path=str(pasta / "sessoes-adk.db"))
    runner = Runner(
        app=App(name="ensaio", root_agent=construir_workflow(repo)),
        session_service=sessoes,
    )

    async def rodar(pedido_id, resposta=None):
        anterior = repo.obter(pedido_id)["pendencia"]
        if resposta is None:
            mensagem = types.Content(role="user", parts=[types.Part(text="Iniciar")])
            invocacao = None
        else:
            repo.consumir_pendencia(pedido_id, anterior["id"])
            mensagem = types.Content(role="user", parts=[types.Part(
                function_response=types.FunctionResponse(
                    id=anterior["id"], name="adk_request_input", response=resposta
                )
            )])
            invocacao = repo.invocacao(pedido_id)
        async for evento in runner.run_async(
            user_id="rh", session_id=pedido_id,
            invocation_id=invocacao, new_message=mensagem,
        ):
            repo.atualizar(pedido_id, invocation_id=evento.invocation_id)
            if evento.error_code:
                raise RuntimeError(f"{evento.error_code}: {evento.error_message}")
            for chamada in evento.get_function_calls():
                if chamada.name == "adk_request_input":
                    args = chamada.args
                    repo.abrir_pendencia(pedido_id, {
                        "id": chamada.id, "mensagem": args["message"],
                        **args["payload"],
                    })
        return repo.obter(pedido_id)

    async def abrir(texto):
        pedido_id = repo.criar(texto)
        await sessoes.create_session(app_name="ensaio", user_id="rh",
            session_id=pedido_id, state={"texto": texto, "historico": []})
        return await rodar(pedido_id)

    async with httpx.AsyncClient(base_url=SISTEMAS_URL, timeout=30) as admin:
        async def reset():
            (await admin.post("/admin/reset")).raise_for_status()

        async def estado(pessoa):
            r = await admin.get("/admin/estado", params={"email": f"{pessoa}@nimbus.dev"})
            r.raise_for_status()
            return r.json()

        try:
            await reset()
            rodrigo = await abrir("Admissao do Rodrigo Salles como analista de produto pleno, comeca semana que vem.")
            assert rodrigo["pendencia"]["tipo"] == "dado_faltante"
            registro = (await admin.get("/admin/registro")).json()
            assert registro == []
            primeira = rodrigo["pendencia"]["id"]
            rodrigo = await rodar(rodrigo["pedido_id"], {"texto": "E do time Juridico"})
            assert rodrigo["pendencia"]["id"] != primeira
            assert (await admin.get("/admin/registro")).json() == []
            rodrigo = await rodar(rodrigo["pedido_id"], {"texto": "E do time de Dados"})
            assert rodrigo["situacao"] == "concluido", rodrigo
            verificar("rodrigo.salles", "--time","dados","--cargo","analista-de-produto","--nivel","pleno")
            print("6.2: Rodrigo sem time, Juridico, Dados OK", flush=True)

            await reset()
            carla = await abrir("Admissao da Carla Mendes, engenheira de software plena no time de Risco, inicio em 10/03.")
            assert carla["situacao"] == "concluido", carla
            verificar("carla.mendes", "--time","risco","--cargo","engenheiro-de-software","--nivel","pleno")
            assert sobrepostos((await admin.get("/admin/registro")).json())
            print("6.3: Carla e sobreposicao real OK", flush=True)

            await reset()
            beatriz = await abrir("Admissao da Beatriz Nunes, engenheira de software senior no time de Plataforma, entra dia 01/04.")
            pendencia = beatriz["pendencia"]
            assert pendencia["gestor"]["nome"] == "Sofia Arantes"
            sensiveis = {("github","infraestrutura"), ("nuvem","deploy-producao")}
            assert {(a["sistema"], a["recurso"]) for a in pendencia["acessos_sensiveis"]} == sensiveis
            assert not sensiveis & {(a["sistema"],a["recurso"]) for a in beatriz["acessos"]["criados"]}
            verificar("beatriz.nunes", "--time","plataforma","--cargo","engenheiro-de-software","--nivel","senior","--sem-sensiveis")
            beatriz = await rodar(beatriz["pedido_id"], {"aprovado": False})
            assert beatriz["situacao"] == "concluido"
            verificar("beatriz.nunes", "--time","plataforma","--cargo","engenheiro-de-software","--nivel","senior","--sem-sensiveis")
            print("6.4: Beatriz aguarda sem sensiveis e recusa conclui OK", flush=True)

            await reset()
            priscila = await estado("priscila.alencar")
            marcos = await abrir("Desligamento do Marcos Vieira, ultimo dia 30/04.")
            assert marcos["situacao"] == "concluido"
            verificar("marcos.vieira", "--desligado")
            assert await estado("priscila.alencar") == priscila
            (await admin.post("/admin/falhas", json={"email":{"modo":"indisponivel","vezes":2}})).raise_for_status()
            priscila = await abrir("Desligamento da Priscila Alencar.")
            assert priscila["situacao"] == "concluido"
            verificar("priscila.alencar", "--desligado")
            assert not any(i["efeito"] == "duplicado" for i in (await admin.get("/admin/registro")).json())
            print("6.5: desligamentos e isolamento de terceiros OK", flush=True)
        finally:
            (await admin.post("/admin/falhas", json={
                s: {"modo":"nenhum"} for s in ("email","github","chat","nuvem")
            })).raise_for_status()
            await reset()
            await runner.close()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="nimbus-workflow-") as pasta:
        asyncio.run(executar(Path(pasta)))
    print("WORKFLOW: OK")
