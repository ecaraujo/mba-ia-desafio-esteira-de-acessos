import json

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from esteira.config import DIRETORIO_URL


async def _chamar(nome: str, argumentos: dict):
    async with streamable_http_client(DIRETORIO_URL) as (leitura, escrita, _):
        async with ClientSession(leitura, escrita) as sessao:
            await sessao.initialize()
            resultado = await sessao.call_tool(nome, argumentos)
            if resultado.isError:
                raise RuntimeError(f"Consulta MCP falhou: {nome}: {resultado.content}")
            if resultado.structuredContent is not None:
                return resultado.structuredContent
            textos = [c.text for c in resultado.content if c.type == "text"]
            if len(textos) != 1:
                raise RuntimeError(f"Resposta MCP invalida: {nome}")
            return json.loads(textos[0])


async def listar_times():
    return await _chamar("listar_times", {})


async def consultar_time(nome_ou_id: str):
    return await _chamar("consultar_time", {"nome_ou_id": nome_ou_id})


async def listar_cargos():
    return await _chamar("listar_cargos", {})


async def consultar_colaborador(nome_ou_email: str):
    return await _chamar("consultar_colaborador", {"nome_ou_email": nome_ou_email})
