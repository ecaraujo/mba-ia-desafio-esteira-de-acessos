import asyncio
import logging
from pathlib import Path

from google.adk.apps import App
from google.adk.runners import Runner
from google.adk.sessions.sqlite_session_service import SqliteSessionService
from google.genai import types

from esteira.auditoria import AuditoriaPlugin
from esteira.config import BANCO_SESSOES
from esteira.modelos import RespostaGestor, RespostaRH
from esteira.repositorio import PendenciaNaoEncontrada, Repositorio
from esteira.workflow import construir_workflow

logger = logging.getLogger(__name__)


class RespostaInvalida(Exception):
    pass


class Servico:
    def __init__(
        self, repositorio: Repositorio, banco_sessoes: Path = BANCO_SESSOES
    ):
        self.repositorio = repositorio
        self.lock = asyncio.Lock()
        banco_sessoes.parent.mkdir(parents=True, exist_ok=True)
        self.sessoes = SqliteSessionService(db_path=str(banco_sessoes))
        self.runner = Runner(
            app=App(name="nimbus_esteira", root_agent=construir_workflow(repositorio),
                    plugins=[AuditoriaPlugin(repositorio)]),
            session_service=self.sessoes,
        )

    async def fechar(self):
        await self.runner.close()

    async def abrir(self, texto: str):
        async with self.lock:
            pedido_id = self.repositorio.criar(texto)
            await self.sessoes.create_session(
                app_name="nimbus_esteira", user_id="rh", session_id=pedido_id,
                state={"texto": texto, "historico": []},
            )
            mensagem = types.Content(role="user", parts=[types.Part(text=texto)])
            return await self._executar(pedido_id, mensagem)

    async def responder(
        self, pedido_id: str, pendencia_id: str, resposta: RespostaRH | RespostaGestor
    ):
        async with self.lock:
            pendencia = self.repositorio.obter(pedido_id)["pendencia"]
            if not pendencia or pendencia["id"] != pendencia_id:
                raise PendenciaNaoEncontrada(pendencia_id)
            esperado = RespostaGestor if pendencia["tipo"] == "aprovacao" else RespostaRH
            if not isinstance(resposta, esperado):
                raise RespostaInvalida(f"A pendencia {pendencia['tipo']} exige {esperado.__name__}.")
            invocation_id = self.repositorio.invocacao(pedido_id)
            if not invocation_id:
                raise RuntimeError("Pendencia sem invocacao persistida.")
            self.repositorio.consumir_pendencia(pedido_id, pendencia_id)
            mensagem = types.Content(role="user", parts=[types.Part(
                function_response=types.FunctionResponse(
                    id=pendencia_id, name="adk_request_input",
                    response=resposta.model_dump(),
                )
            )])
            return await self._executar(pedido_id, mensagem, invocation_id)

    def _falhar(self, pedido_id: str, detalhe: dict):
        self.repositorio.atualizar(pedido_id, situacao="falhou")
        self.repositorio.registrar(pedido_id, "falha", detalhe)
        logger.error("Falha no pedido %s: %s", pedido_id, detalhe)

    async def _executar(
        self, pedido_id: str, mensagem: types.Content, invocation_id: str | None = None
    ):
        try:
            async for evento in self.runner.run_async(
                user_id="rh", session_id=pedido_id,
                invocation_id=invocation_id, new_message=mensagem,
            ):
                self.repositorio.atualizar(pedido_id, invocation_id=evento.invocation_id)
                if evento.error_code:
                    self._falhar(pedido_id, {
                        "codigo": evento.error_code, "mensagem": evento.error_message,
                    })
                for chamada in evento.get_function_calls():
                    if chamada.name == "adk_request_input":
                        args = chamada.args
                        self.repositorio.abrir_pendencia(pedido_id, {
                            "id": chamada.id, "mensagem": args["message"],
                            **args["payload"],
                        })
        except Exception as erro:
            # O ADK emite o evento de erro do nó e depois propaga a exceção
            # (inclusive ExceptionGroup vinda de TaskGroup). A API precisa
            # devolver o objeto do contrato com situacao "falhou", nunca 500.
            logger.exception("Execucao do pedido %s interrompida", pedido_id)
            if self.repositorio.obter(pedido_id)["situacao"] != "falhou":
                self._falhar(pedido_id, {
                    "codigo": type(erro).__name__, "mensagem": str(erro),
                })
        resultado = self.repositorio.obter(pedido_id)
        if resultado["situacao"] != "concluido" and resultado["pendencia"] is None:
            if resultado["situacao"] != "falhou":
                self._falhar(pedido_id, {
                    "codigo": "WorkflowIncompleto",
                    "mensagem": "Workflow encerrou sem conclusao ou pendencia.",
                })
            resultado = self.repositorio.obter(pedido_id)
        return resultado
