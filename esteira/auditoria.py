from google.adk.agents.invocation_context import InvocationContext
from google.adk.events import Event
from google.adk.plugins import BasePlugin
from google.genai import types

from esteira.repositorio import Repositorio


def registrar(repositorio: Repositorio, pedido_id: str, etapa: str, detalhe):
    repositorio.registrar(pedido_id, etapa, detalhe)


class AuditoriaPlugin(BasePlugin):
    def __init__(self, repositorio: Repositorio):
        super().__init__(name="auditoria")
        self.repositorio = repositorio

    async def on_user_message_callback(
        self, *, invocation_context: InvocationContext, user_message: types.Content
    ) -> None:
        registrar(self.repositorio, invocation_context.session.id,
                  "mensagem_usuario", user_message.model_dump(mode="json", exclude_none=True))

    async def on_event_callback(
        self, *, invocation_context: InvocationContext, event: Event
    ) -> None:
        pedido_id = invocation_context.session.id
        for chamada in event.get_function_calls():
            if chamada.name == "adk_request_input":
                registrar(self.repositorio, pedido_id, "pergunta_humana", {
                    "id": chamada.id, **(chamada.args or {}),
                })
        if event.error_code:
            registrar(self.repositorio, pedido_id, "erro_adk", {
                "codigo": event.error_code, "mensagem": event.error_message,
            })
