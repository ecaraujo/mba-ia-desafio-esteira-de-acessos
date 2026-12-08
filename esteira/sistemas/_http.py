import asyncio
from collections.abc import Awaitable, Callable
import random
from typing import Any

import httpx

from esteira.config import SISTEMAS_URL

Auditar = Callable[[dict[str, Any]], None]


class ClienteHTTP:
    def __init__(self, auditar: Auditar):
        self.auditar = auditar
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
        for tentativa in range(1, 11):
            if antes is not None and await antes():
                return None
            detalhe = {
                "sistema": sistema, "operacao": metodo, "recurso": caminho,
                "tentativa": tentativa,
            }
            try:
                resposta = await self.cliente.request(metodo, caminho, **opcoes)
            except (httpx.TimeoutException, httpx.NetworkError) as erro:
                self.auditar({
                    **detalhe, "status": None,
                    "resultado": type(erro).__name__,
                })
                if tentativa == 10:
                    raise
            else:
                self.auditar({
                    **detalhe, "status": resposta.status_code,
                    "resultado": resposta.json() if resposta.content else None,
                })
                if resposta.status_code in aceitos:
                    return resposta
                if resposta.status_code < 500 or tentativa == 10:
                    resposta.raise_for_status()
                    raise RuntimeError(f"Status inesperado: {resposta.status_code}")
            await asyncio.sleep(min(8, 0.5 * 2 ** (tentativa - 1)) + random.uniform(0, .2))
        raise RuntimeError("Retentativas esgotadas.")

    async def consultar(self, sistema: str, caminho: str, **opcoes):
        resposta = await self.executar_com_retentativa(
            sistema, "GET", caminho, **opcoes
        )
        assert resposta is not None
        return resposta.json()
