from contextlib import asynccontextmanager
import os
from typing import Annotated

from fastapi import Depends, FastAPI, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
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


@app.exception_handler(RequestValidationError)
async def corpo_invalido(request: Request, erro: RequestValidationError):
    pedido_id = request.path_params.get("pedido_id")
    if pedido_id is not None:
        try:
            obter_servico(request).repositorio.obter(pedido_id)
        except PedidoNaoEncontrado as ausente:
            return await pedido_nao_encontrado(request, ausente)
    return await request_validation_exception_handler(request, erro)


@app.post("/pedidos", status_code=201, response_model=PedidoPublico)
async def abrir(corpo: AbrirPedido, servico: ServicoAtual):
    return await servico.abrir(corpo.texto)


@app.post("/pedidos/{pedido_id}/respostas", response_model=PedidoPublico)
async def responder(pedido_id: str, corpo: ResponderPedido, servico: ServicoAtual):
    return await servico.responder(pedido_id, corpo.pendencia_id, corpo.resposta)


@app.get("/pedidos/{pedido_id}", response_model=PedidoPublico)
async def consultar(pedido_id: str, servico: ServicoAtual):
    return await servico.consultar(pedido_id)


@app.get("/pedidos/{pedido_id}/trilha")
async def trilha(pedido_id: str, servico: ServicoAtual):
    return servico.repositorio.trilha(pedido_id)
