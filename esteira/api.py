from contextlib import asynccontextmanager
import os
from typing import Annotated

from fastapi import APIRouter, Depends, FastAPI, Request
from fastapi.routing import APIRoute
from fastapi.responses import JSONResponse

from esteira.modelos import AbrirPedido, PedidoPublico, ResponderPedido
from esteira.repositorio import PedidoNaoEncontrado, PendenciaNaoEncontrada, Repositorio
from esteira.servico import RespostaInvalida, Servico


@asynccontextmanager
async def lifespan(app: FastAPI):
    if not os.getenv("GOOGLE_API_KEY"):
        raise RuntimeError("Preencha GOOGLE_API_KEY no .env antes de iniciar a API.")
    app.state.servico = Servico(Repositorio())
    try:
        yield
    finally:
        await app.state.servico.fechar()


app = FastAPI(title="Esteira de acessos da Nimbus", lifespan=lifespan)


def obter_servico(request: Request) -> Servico:
    return request.app.state.servico


ServicoAtual = Annotated[Servico, Depends(obter_servico)]


@app.exception_handler(PedidoNaoEncontrado)
async def pedido_nao_encontrado(_: Request, erro: PedidoNaoEncontrado):
    return JSONResponse(status_code=404, content={"detail": f"Pedido nao encontrado: {erro}"})


@app.exception_handler(PendenciaNaoEncontrada)
async def pendencia_nao_encontrada(_: Request, erro: PendenciaNaoEncontrada):
    return JSONResponse(status_code=409, content={"detail": f"Pendencia nao encontrada: {erro}"})


@app.exception_handler(RespostaInvalida)
async def resposta_invalida(_: Request, erro: RespostaInvalida):
    return JSONResponse(status_code=422, content={"detail": str(erro)})


class RotaDePedidoPublicado(APIRoute):
    def get_route_handler(self):
        processar = super().get_route_handler()

        async def verificar_publicacao(request: Request):
            await obter_servico(request).consultar(request.path_params["pedido_id"])
            return await processar(request)

        return verificar_publicacao


rotas_publicadas = APIRouter(route_class=RotaDePedidoPublicado)


@app.post("/pedidos", status_code=201, response_model=PedidoPublico)
async def abrir(corpo: AbrirPedido, servico: ServicoAtual):
    return await servico.abrir(corpo.texto)


@rotas_publicadas.post("/pedidos/{pedido_id}/respostas", response_model=PedidoPublico)
async def responder(pedido_id: str, corpo: ResponderPedido, servico: ServicoAtual):
    return await servico.responder(pedido_id, corpo.pendencia_id, corpo.resposta)


@app.get("/pedidos/{pedido_id}", response_model=PedidoPublico)
async def consultar(pedido_id: str, servico: ServicoAtual):
    return await servico.consultar(pedido_id)


@rotas_publicadas.get("/pedidos/{pedido_id}/trilha")
async def trilha(pedido_id: str, servico: ServicoAtual):
    return servico.repositorio.trilha(pedido_id)


app.include_router(rotas_publicadas)
