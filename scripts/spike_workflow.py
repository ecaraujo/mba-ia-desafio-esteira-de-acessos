"""Verifica pausa paralela e retomada em outro processo, sem LLM."""

import asyncio
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from google.adk.agents.context import Context
from google.adk.apps import App
from google.adk.events import RequestInput
from google.adk.runners import Runner
from google.adk.sessions.sqlite_session_service import SqliteSessionService
from google.adk.workflow import START, JoinNode, Workflow, node
from google.genai import types


def construir():
    def ramo(indice):
        async def executar():
            await asyncio.sleep(0.8)
            return {"ramo": indice}

        return node(executar, name=f"ramo_{indice}")

    @node
    async def aguardar():
        return RequestInput(message="Aprovar?", payload={"tipo": "aprovacao"})

    @node
    async def concluir(ctx: Context, node_input):
        ctx.state["concluido"] = node_input
        return node_input

    ramos = tuple(ramo(i) for i in range(4)) + (aguardar,)
    juntar = JoinNode(name="juntar")
    return Workflow(
        name="spike",
        edges=[(START, ramos), (ramos, juntar, concluir)],
    )


async def executar(pasta: Path, retomar: bool):
    sessoes = SqliteSessionService(db_path=str(pasta / "sessoes.db"))
    runner = Runner(
        app=App(name="spike", root_agent=construir()), session_service=sessoes
    )
    try:
        if retomar:
            pausa = json.loads((pasta / "pausa.json").read_text())
            mensagem = types.Content(
                role="user",
                parts=[types.Part(function_response=types.FunctionResponse(
                    name="adk_request_input",
                    id=pausa["interrupt_id"],
                    response={"aprovado": True},
                ))],
            )
            invocacao = pausa["invocation_id"]
        else:
            await sessoes.create_session(
                app_name="spike", user_id="rh", session_id="pedido"
            )
            mensagem = types.Content(role="user", parts=[types.Part(text="Iniciar")])
            invocacao = None
        eventos = []
        inicio = time.monotonic()
        async for evento in runner.run_async(
            user_id="rh", session_id="pedido",
            invocation_id=invocacao, new_message=mensagem,
        ):
            eventos.append(evento)
        duracao = time.monotonic() - inicio
        sessao = await sessoes.get_session(
            app_name="spike", user_id="rh", session_id="pedido"
        )
        assert sessao is not None
        if retomar:
            resultado = sessao.state["concluido"]
            assert set(resultado) == {f"ramo_{i}" for i in range(4)} | {"aguardar"}
            for i in range(4):
                assert resultado[f"ramo_{i}"] == {"ramo": i}
            assert resultado["aguardar"] == {"aprovado": True}
            assert not any(
                e.node_info and "/ramo_" in e.node_info.path
                and e.output is not None for e in eventos
            )
            print("RETOMADA: JoinNode preservou os quatro resultados; sem reexecucao")
        else:
            concluidos = [
                e.output["ramo"] for e in eventos
                if isinstance(e.output, dict) and "ramo" in e.output
            ]
            assert sorted(concluidos) == list(range(4)), concluidos
            assert "concluido" not in sessao.state
            pausas = [
                chamada for e in eventos for chamada in e.get_function_calls()
                if chamada.name == "adk_request_input"
            ]
            assert len(pausas) == 1
            pausa = pausas[0]
            assert pausa.id
            (pasta / "pausa.json").write_text(json.dumps({
                "interrupt_id": pausa.id,
                "invocation_id": eventos[-1].invocation_id,
            }))
            print(f"PAUSA: quatro ramos terminaram em {duracao:.2f}s; interrupt_id presente")
    finally:
        await runner.close()


if __name__ == "__main__":
    if len(sys.argv) > 1:
        asyncio.run(executar(Path(sys.argv[2]), sys.argv[1] == "retomar"))
    else:
        with tempfile.TemporaryDirectory(prefix="nimbus-spike-") as pasta:
            for fase in ("iniciar", "retomar"):
                subprocess.run([sys.executable, __file__, fase, pasta], check=True)
        print("SPIKE: OK (dois processos independentes)")
