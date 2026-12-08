"""Extracao real com Gemini, uma chamada por texto, sem dublê."""

import asyncio
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from esteira import diretorio
from esteira.agente import criar_agente
from esteira.modelos import PedidoExtraido


async def executar():
    times = await diretorio.listar_times()
    cargos = await diretorio.listar_cargos()
    catalogo = {"times": [
        {"id": t["id"], "nome": t["nome"]} for t in times["times"]
    ], **cargos}
    textos = [
        ("Admissao da Carla Mendes, engenheira de software plena no time de Risco, inicio em 10/03.",
         ("admissao", "Carla Mendes", "risco", "engenheiro-de-software", "pleno")),
        ("Admissao do Rodrigo Salles como analista de produto pleno, comeca semana que vem.",
         ("admissao", "Rodrigo Salles", None, "analista-de-produto", "pleno")),
        ("Admissao da Beatriz Nunes, engenheira de software senior no time de Plataforma, entra dia 01/04.",
         ("admissao", "Beatriz Nunes", "plataforma", "engenheiro-de-software", "senior")),
        ("Admissao do Tiago Prado, engenheiro de software senior no time de Plataforma.",
         ("admissao", "Tiago Prado", "plataforma", "engenheiro-de-software", "senior")),
        ("Admissao da Renata Duarte, analista de produto junior no time de Pagamentos.",
         ("admissao", "Renata Duarte", "pagamentos", "analista-de-produto", "junior")),
        ("Desligamento do Marcos Vieira, ultimo dia 30/04.",
         ("desligamento", "Marcos Vieira", None, None, None)),
    ]
    sessoes = InMemorySessionService()
    runner = Runner(app_name="ensaio", agent=criar_agente(), session_service=sessoes)
    try:
        for indice, (texto, esperado) in enumerate(textos):
            sid = str(indice)
            await sessoes.create_session(app_name="ensaio", user_id="rh", session_id=sid,
                state={"catalogo": catalogo, "texto": texto, "historico": []})
            async for evento in runner.run_async(
                user_id="rh", session_id=sid,
                new_message=types.Content(role="user", parts=[types.Part(text=texto)]),
            ):
                if evento.error_code:
                    raise RuntimeError(f"{evento.error_code}: {evento.error_message}")
            sessao = await sessoes.get_session(app_name="ensaio", user_id="rh", session_id=sid)
            assert sessao is not None
            extraido = PedidoExtraido.model_validate(sessao.state["extracao"])
            obtido = tuple(getattr(extraido, k) for k in ("tipo","pessoa","time","cargo","nivel"))
            assert obtido == esperado, (obtido, esperado)
            print(json.dumps(extraido.model_dump(), ensure_ascii=True), flush=True)
    finally:
        await runner.close()
    print("AGENTE: 6/6 OK")


if __name__ == "__main__":
    asyncio.run(executar())
