"""Contrato HTTP e reinicio real da API; encerra somente processos que criou."""

import json
from pathlib import Path
import socket
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import httpx

from esteira.config import RAIZ, SISTEMAS_URL

API_URL = "http://localhost:8000"
CAMPOS = {"pedido_id", "situacao", "pendencia", "pedido", "acessos"}


class ProcessoAPI:
    def __init__(self):
        self.processo = None
        self.log = None

    def iniciar(self):
        if self.processo is not None:
            raise RuntimeError("API de validacao ja iniciada.")
        with socket.socket() as porta:
            if porta.connect_ex(("127.0.0.1", 8000)) == 0:
                raise RuntimeError("Porta 8000 ocupada; pare sua API antes da validacao.")
        caminho_log = RAIZ / "var" / "api-validacao.log"
        caminho_log.parent.mkdir(parents=True, exist_ok=True)
        self.log = caminho_log.open("a", encoding="utf-8")
        self.processo = subprocess.Popen(
            [sys.executable, "-m", "esteira"], cwd=RAIZ,
            stdout=self.log, stderr=subprocess.STDOUT,
        )
        try:
            with httpx.Client(base_url=API_URL, timeout=1) as cliente:
                for _ in range(120):
                    if self.processo.poll() is not None:
                        raise RuntimeError(f"API encerrou; consulte {caminho_log}")
                    try:
                        resposta = cliente.get("/")
                    except (httpx.ConnectError, httpx.ConnectTimeout):
                        time.sleep(.25)
                    else:
                        assert resposta.status_code == 404
                        return
                raise TimeoutError(f"API nao iniciou; consulte {caminho_log}")
        except (RuntimeError, TimeoutError, AssertionError, httpx.HTTPError):
            self.parar()
            raise

    def parar(self):
        if self.processo is not None:
            self.processo.terminate()
            try:
                self.processo.wait(timeout=15)
            except subprocess.TimeoutExpired:
                self.processo.kill()
                self.processo.wait(timeout=5)
            finally:
                self.processo = None
            for _ in range(60):
                with socket.socket() as porta:
                    porta.settimeout(.2)
                    if porta.connect_ex(("127.0.0.1", 8000)) != 0:
                        break
                time.sleep(.25)
            else:
                raise RuntimeError("A API nao liberou a porta apos encerrar o processo.")
        if self.log is not None:
            self.log.close()
            self.log = None


def objeto(resposta: httpx.Response, status=200):
    assert resposta.status_code == status, (resposta.status_code, resposta.text)
    pedido = resposta.json()
    assert set(pedido) == CAMPOS, pedido
    assert pedido["situacao"] in {"concluido","aguardando_resposta","falhou"}
    return pedido


def verificar(pessoa: str, *argumentos):
    processo = subprocess.run(
        [sys.executable, "-m", "nimbus.verificar", "--pessoa",
         f"{pessoa}@nimbus.dev", *argumentos],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    if processo.returncode != 0:
        raise AssertionError(processo.stdout + processo.stderr)
    return processo.returncode


def executar():
    processo = ProcessoAPI()
    with httpx.Client(base_url=SISTEMAS_URL, timeout=30) as admin:
        admin.post("/admin/reset").raise_for_status()
        try:
            processo.iniciar()
            with httpx.Client(base_url=API_URL, timeout=180) as api:
                assert api.post("/pedidos", json={}).status_code == 422
                for caminho in ("/pedidos/ausente", "/pedidos/ausente/trilha"):
                    assert api.get(caminho).status_code == 404
                assert api.post("/pedidos/ausente/respostas", json={
                    "pendencia_id":"ausente", "resposta":{"aprovado":True}
                }).status_code == 404
                pedido = objeto(api.post("/pedidos", json={
                    "texto":"Admissao do Tiago Prado, engenheiro de software senior no time de Plataforma."
                }), 201)
                assert pedido["situacao"] == "aguardando_resposta", pedido
                pid = pedido["pedido_id"]
                pendencia = pedido["pendencia"]["id"]
                assert pedido["pendencia"]["gestor"]["nome"] == "Sofia Arantes"
                assert api.post(f"/pedidos/{pid}/respostas", json={
                    "pendencia_id":"invalida", "resposta":{"aprovado":True}
                }).status_code == 409
                assert api.post(f"/pedidos/{pid}/respostas", json={
                    "pendencia_id":pendencia, "resposta":{"texto":"sim"}
                }).status_code == 422
                trilha = api.get(f"/pedidos/{pid}/trilha").json()
                processo.parar()
                processo.iniciar()
                assert objeto(api.get(f"/pedidos/{pid}")) == pedido
                assert api.get(f"/pedidos/{pid}/trilha").json() == trilha
                anterior = len(admin.get("/admin/registro").json())
                corpo = {"pendencia_id":pendencia, "resposta":{"aprovado":True}}
                resultado = objeto(api.post(f"/pedidos/{pid}/respostas", json=corpo))
                assert resultado["situacao"] == "concluido", resultado
                assert verificar("tiago.prado", "--time","plataforma","--cargo",
                                 "engenheiro-de-software","--nivel","senior") == 0
                registro = admin.get("/admin/registro").json()
                novas_escritas = [i for i in registro[anterior:]
                    if i["operacao"] in ("adicionar_membro","atribuir_papel","criar_conta")]
                assert len(novas_escritas) == 2, novas_escritas
                assert {i["sistema"] for i in novas_escritas} == {"github","nuvem"}
                tamanho = len(registro)
                assert api.post(f"/pedidos/{pid}/respostas", json=corpo).status_code == 409
                assert len(admin.get("/admin/registro").json()) == tamanho
                assert not any(i["efeito"] == "duplicado" for i in registro)
                print("API: contrato 201/200/404/409/422 OK; reinicio real; somente sensiveis na retomada; resposta repetida sem chamadas")
        finally:
            processo.parar()
            admin.post("/admin/falhas", json={
                s:{"modo":"nenhum"} for s in ("email","github","chat","nuvem")
            }).raise_for_status()
            admin.post("/admin/reset").raise_for_status()


if __name__ == "__main__":
    executar()
