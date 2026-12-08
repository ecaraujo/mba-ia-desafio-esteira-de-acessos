"""Cenario real de aprovacao com plugin e trilha persistida."""

import asyncio
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from google.adk.apps import App
from google.adk.runners import Runner
from google.adk.sessions.sqlite_session_service import SqliteSessionService
from google.genai import types
import httpx

from esteira.auditoria import AuditoriaPlugin
from esteira.config import SISTEMAS_URL
from esteira.repositorio import Repositorio
from esteira.workflow import construir_workflow


async def executar(pasta: Path):
    repo = Repositorio(pasta / "esteira.db")
    texto = "Admissao do Tiago Prado, engenheiro de software senior no time de Plataforma."
    pedido_id = repo.criar(texto)
    sessoes = SqliteSessionService(db_path=str(pasta / "adk.db"))
    runner = Runner(app=App(
        name="auditoria", root_agent=construir_workflow(repo),
        plugins=[AuditoriaPlugin(repo)],
    ), session_service=sessoes)
    async with httpx.AsyncClient(base_url=SISTEMAS_URL) as admin:
        (await admin.post("/admin/reset")).raise_for_status()
        try:
            await sessoes.create_session(app_name="auditoria", user_id="rh",
                session_id=pedido_id, state={"texto": texto, "historico": []})
            interrupcao = None
            invocacao = None
            async for evento in runner.run_async(
                user_id="rh", session_id=pedido_id,
                new_message=types.Content(role="user", parts=[types.Part(text=texto)]),
            ):
                assert not evento.error_code, evento.error_message
                invocacao = evento.invocation_id
                for chamada in evento.get_function_calls():
                    if chamada.name == "adk_request_input":
                        interrupcao = chamada.id
            assert interrupcao and invocacao
            mensagem = types.Content(role="user", parts=[types.Part(
                function_response=types.FunctionResponse(
                    id=interrupcao, name="adk_request_input", response={"aprovado": True}
                )
            )])
            async for evento in runner.run_async(
                user_id="rh", session_id=pedido_id,
                invocation_id=invocacao, new_message=mensagem,
            ):
                assert not evento.error_code, evento.error_message
            trilha = repo.trilha(pedido_id)
            etapas = {i["etapa"] for i in trilha}
            assert {"mensagem_usuario","pedido_estruturado","pergunta_humana",
                    "politica","decisao_gestor","chamada_sistema","conclusao"} <= etapas
            assert any(i["etapa"] == "decisao_gestor"
                       and i["detalhe"]["aprovado"] is True for i in trilha)
            assert all(set(i) == {"horario","etapa","detalhe"} for i in trilha)
            assert [i["horario"] for i in trilha] == sorted(i["horario"] for i in trilha)
            await runner.close()
            assert Repositorio(repo.banco).trilha(pedido_id) == trilha
            print(f"AUDITORIA: OK; {len(trilha)} itens persistidos, extracao, decisao e chamadas presentes")
        finally:
            (await admin.post("/admin/reset")).raise_for_status()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="nimbus-auditoria-") as pasta:
        asyncio.run(executar(Path(pasta)))
