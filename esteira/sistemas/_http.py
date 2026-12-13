import asyncio
from collections.abc import Awaitable, Callable
from itertools import count
import random
from typing import Any

import httpx

from esteira.config import SISTEMAS_URL

Auditar = Callable[[dict[str, Any]], None]


class ClienteHTTP:
    def __init__(self, auditar: Auditar, *, limite_tentativas: int | None = 10):
        self.auditar = auditar
        self.limite_tentativas = limite_tentativas
        self.cliente = httpx.AsyncClient(base_url=SISTEMAS_URL, timeout=30)

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        await self.cliente.aclose()

    async def executar_com_retentativa(
        self,
        sistema: str,
        metodo: str,
        caminho: str,
        *,
        aceitos: tuple[int, ...] = (200,),
        antes: Callable[[], Awaitable[bool]] | None = None,
        **opcoes,
    ) -> httpx.Response | None:
        espera = 0.5
        for tentativa in count(1):
            if antes is not None and await antes():
                return None
            detalhe = {
                "sistema": sistema, "operacao": metodo, "recurso": caminho,
                "tentativa": tentativa,
            }
            try:
                resposta = await self.cliente.request(metodo, caminho, **opcoes)
            except (httpx.TimeoutException, httpx.NetworkError, httpx.RemoteProtocolError) as erro:
                self.auditar({
                    **detalhe, "status": None,
                    "resultado": type(erro).__name__,
                })
                if tentativa == self.limite_tentativas:
                    raise
            else:
                try:
                    resultado = resposta.json() if resposta.content else None
                except ValueError:
                    resultado = resposta.text
                self.auditar({
                    **detalhe, "status": resposta.status_code,
                    "resultado": resultado,
                })
                if resposta.status_code in aceitos:
                    return resposta
                if resposta.status_code < 500 or tentativa == self.limite_tentativas:
                    resposta.raise_for_status()
                    raise RuntimeError(f"Status inesperado: {resposta.status_code}")
            await asyncio.sleep(espera + random.uniform(0, .2))
            espera = min(8, espera * 2)

    async def consultar(self, sistema: str, caminho: str, **opcoes):
        resposta = await self.executar_com_retentativa(
            sistema, "GET", caminho, **opcoes
        )
        assert resposta is not None
        return resposta.json()
