import asyncio
from contextlib import contextmanager
import logging
from pathlib import Path

from google.adk.apps import App
from google.adk.runners import Runner
from google.adk.sessions.sqlite_session_service import SqliteSessionService
from google.genai import types
from google.genai.errors import APIError

from esteira.auditoria import AuditoriaPlugin
from esteira.config import BANCO_SESSOES
from esteira.modelos import RespostaGestor, RespostaRH
from esteira.repositorio import PedidoNaoEncontrado, PendenciaNaoEncontrada, Repositorio
from esteira.workflow import construir_workflow

logger = logging.getLogger(__name__)


class RespostaInvalida(Exception):
    pass


def _erro_gemini_transitorio(erro: BaseException) -> bool:
    if isinstance(erro, BaseExceptionGroup):
        return all(_erro_gemini_transitorio(e) for e in erro.exceptions)
    return isinstance(erro, APIError) and erro.code in (429, 503)


class Servico:
    def __init__(
        self, repositorio: Repositorio, banco_sessoes: Path = BANCO_SESSOES
    ):
        self.repositorio = repositorio
        self.lock = asyncio.Lock()
        self._ultima_resposta: dict[str, dict | None] = {}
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
            with self._preservar_resposta(pedido_id, None):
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
            anterior = self.repositorio.obter(pedido_id)
            pendencia = anterior["pendencia"]
            if not pendencia or pendencia["id"] != pendencia_id:
                raise PendenciaNaoEncontrada(pendencia_id)
            esperado = RespostaGestor if pendencia["tipo"] == "aprovacao" else RespostaRH
            if not isinstance(resposta, esperado):
                raise RespostaInvalida(f"A pendencia {pendencia['tipo']} exige {esperado.__name__}.")
            with self._preservar_resposta(pedido_id, anterior):
                invocation_id = self.repositorio.invocacao(pedido_id)
                if invocation_id is None and isinstance(resposta, RespostaRH):
                    sessao = await self.sessoes.get_session(
                        app_name="nimbus_esteira", user_id="rh", session_id=pedido_id,
                    )
                    if sessao is None:
                        raise RuntimeError("Sessao do pedido ausente.")
                    historico = [*sessao.state.get("historico", []),
                                 {"pergunta": pendencia["mensagem"], "resposta": resposta.texto}]
                    self.repositorio.consumir_pendencia(pedido_id, pendencia_id)
                    self.repositorio.registrar(pedido_id, "resposta_rh", resposta.model_dump())
                    mensagem = types.Content(role="user", parts=[types.Part(text=resposta.texto)])
                    return await self._executar(pedido_id, mensagem, pendencia_rh=pendencia_id,
                                                estado={"historico": historico})
                if invocation_id is None:
                    raise RuntimeError("Aprovacao sem invocacao persistida.")
                self.repositorio.consumir_pendencia(pedido_id, pendencia_id)
                mensagem = types.Content(role="user", parts=[types.Part(
                    function_response=types.FunctionResponse(
                        id=pendencia_id, name="adk_request_input",
                        response=resposta.model_dump(),
                    )
                )])
                return await self._executar(pedido_id, mensagem, invocation_id,
                                            pendencia_rh=pendencia_id if isinstance(resposta, RespostaRH) else None)

    @contextmanager
    def _preservar_resposta(self, pedido_id: str, anterior: dict | None):
        self._ultima_resposta[pedido_id] = anterior
        try:
            yield
        finally:
            del self._ultima_resposta[pedido_id]

    async def consultar(self, pedido_id: str):
        if pedido_id in self._ultima_resposta:
            anterior = self._ultima_resposta[pedido_id]
            if anterior is None:
                raise PedidoNaoEncontrado(pedido_id)
            return anterior
        return self.repositorio.obter(pedido_id)

    async def _executar(
        self, pedido_id: str, mensagem: types.Content, invocation_id: str | None = None,
        *, pendencia_rh: str | None = None, estado: dict | None = None,
    ):
        erro_interpretacao = None
        try:
            async for evento in self.runner.run_async(
                user_id="rh", session_id=pedido_id,
                invocation_id=invocation_id, new_message=mensagem, state_delta=estado,
            ):
                self.repositorio.atualizar(pedido_id, invocation_id=evento.invocation_id)
                if (evento.node_info and evento.node_info.path.split("/")[-1] == "interpretar"
                        and evento.error_code in {"RESOURCE_EXHAUSTED", "UNAVAILABLE"}):
                    erro_interpretacao = {"codigo": evento.error_code}
                for chamada in evento.get_function_calls():
                    if chamada.name == "adk_request_input":
                        args = chamada.args
                        self.repositorio.abrir_pendencia(pedido_id, {
                            "id": chamada.id, "mensagem": args["message"],
                            **args["payload"],
                        })
        except Exception as erro:
            detalhe = {"codigo": type(erro).__name__, "mensagem": str(erro)}
            if _erro_gemini_transitorio(erro):
                erro_interpretacao = detalhe
            logger.exception("Execucao do pedido %s interrompida", pedido_id)
        else:
            resultado = self.repositorio.obter(pedido_id)
            if resultado["situacao"] == "concluido" or resultado["pendencia"]:
                return resultado
            detalhe = {"codigo": "WorkflowIncompleto",
                       "mensagem": "Workflow encerrou sem conclusao ou pendencia."}
        if pendencia_rh and erro_interpretacao and self.repositorio.reabrir_pendencia_rh(
            pedido_id, pendencia_rh, erro_interpretacao
        ):
            return self.repositorio.obter(pedido_id)
        self.repositorio.falhar(pedido_id, detalhe)
        return self.repositorio.obter(pedido_id)
