"""Passos 1 a 11 do enunciado, com reinicio real ou assistido no passo 7."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import httpx

from esteira.config import RAIZ, SISTEMAS_URL
from testar_api import API_URL, ProcessoAPI, objeto, verificar
from testar_workflow import sobrepostos


def executar(reinicio_manual=False):
    processo = None if reinicio_manual else ProcessoAPI()
    with httpx.Client(base_url=SISTEMAS_URL, timeout=30) as admin:
        with httpx.Client(base_url=API_URL, timeout=180) as api:
            def registro():
                r = admin.get("/admin/registro")
                r.raise_for_status()
                itens = r.json()
                assert not any(i["efeito"] == "duplicado" for i in itens), "Efeito duplicado"
                return itens

            def reset():
                registro()
                admin.post("/admin/reset").raise_for_status()

            def estado(pessoa):
                r = admin.get("/admin/estado", params={"email": f"{pessoa}@nimbus.dev"})
                r.raise_for_status()
                return r.json()

            def abrir(texto):
                pedido = objeto(api.post("/pedidos", json={"texto":texto}), 201)
                assert pedido["situacao"] != "falhou", pedido
                return pedido

            def responder(pedido, resposta):
                return objeto(api.post(f"/pedidos/{pedido['pedido_id']}/respostas", json={
                    "pendencia_id":pedido["pendencia"]["id"], "resposta":resposta,
                }))

            def vazio(pessoa):
                e = estado(pessoa)
                assert e == {"email":False,"times_github":[],"canais":[],"papeis_nuvem":[]}, e

            def conforme(pessoa, time, cargo, nivel, sem_sensiveis=False):
                args = ["--time",time,"--cargo",cargo,"--nivel",nivel]
                if sem_sensiveis:
                    args += ["--sem-sensiveis"]
                assert verificar(pessoa, *args) == 0

            def passou(passo, detalhe):
                registro()
                print(f"PASSO {passo:02d}: OK - {detalhe}", flush=True)

            try:
                if processo:
                    processo.iniciar()
                reset()
                assert estado("marcos.vieira")["email"] is True
                passou(1, "servicos e API responsivos; estado inicial do Marcos")

                reset()
                carla = abrir("Admissao da Carla Mendes, engenheira de software plena no time de Risco, inicio em 10/03.")
                assert carla["situacao"] == "concluido" and carla["pendencia"] is None
                conforme("carla.mendes","risco","engenheiro-de-software","pleno")
                assert sobrepostos(registro())
                passou(2, "Carla conforme; escritas de sistemas diferentes sobrepostas")

                reset()
                rodrigo = abrir("Admissao do Rodrigo Salles como analista de produto pleno, comeca semana que vem.")
                assert rodrigo["situacao"] == "aguardando_resposta"
                assert rodrigo["pendencia"]["tipo"] == "dado_faltante"
                vazio("rodrigo.salles")
                assert registro() == []
                passou(3, "Rodrigo sem time; nenhum acesso criado")

                primeira = rodrigo["pendencia"]["id"]
                rodrigo = responder(rodrigo, {"texto":"E do time Juridico"})
                assert rodrigo["situacao"] == "aguardando_resposta"
                assert rodrigo["pendencia"]["id"] != primeira
                vazio("rodrigo.salles")
                assert registro() == []
                rodrigo = responder(rodrigo, {"texto":"E do time de Dados"})
                assert rodrigo["situacao"] == "concluido"
                conforme("rodrigo.salles","dados","analista-de-produto","pleno")
                passou(4, "Juridico rejeitado; Dados aceito; Rodrigo conforme")

                reset()
                beatriz = abrir("Admissao da Beatriz Nunes, engenheira de software senior no time de Plataforma, entra dia 01/04.")
                assert beatriz["situacao"] == "aguardando_resposta"
                assert beatriz["pendencia"]["tipo"] == "aprovacao"
                assert beatriz["pendencia"]["gestor"]["nome"] == "Sofia Arantes"
                e = estado("beatriz.nunes")
                assert "infraestrutura" not in e["times_github"]
                assert "deploy-producao" not in {a["papel"] for a in e["papeis_nuvem"]}
                conforme("beatriz.nunes","plataforma","engenheiro-de-software","senior",True)
                passou(5, "Sofia identificada; comuns criados e sensiveis ausentes")

                beatriz = responder(beatriz, {"aprovado":False})
                assert beatriz["situacao"] == "concluido"
                conforme("beatriz.nunes","plataforma","engenheiro-de-software","senior",True)
                passou(6, "recusa concluiu; Beatriz conforme sem sensiveis")

                reset()
                tiago = abrir("Admissao do Tiago Prado, engenheiro de software senior no time de Plataforma.")
                assert tiago["pendencia"]["tipo"] == "aprovacao"
                pid = tiago["pedido_id"]
                trilha_antes = api.get(f"/pedidos/{pid}/trilha").json()
                if processo:
                    processo.parar()
                    processo.iniciar()
                else:
                    input("Pare a API com Ctrl+C, suba com uv run python -m esteira e pressione Enter: ")
                assert objeto(api.get(f"/pedidos/{pid}")) == tiago
                assert api.get(f"/pedidos/{pid}/trilha").json() == trilha_antes
                antes = len(registro())
                corpo = {"pendencia_id":tiago["pendencia"]["id"], "resposta":{"aprovado":True}}
                tiago = objeto(api.post(f"/pedidos/{pid}/respostas", json=corpo))
                assert tiago["situacao"] == "concluido"
                novas = [i for i in registro()[antes:] if i["operacao"] in
                         ("criar_conta","adicionar_membro","atribuir_papel")]
                assert len(novas) == 2 and {i["sistema"] for i in novas} == {"github","nuvem"}
                conforme("tiago.prado","plataforma","engenheiro-de-software","senior")
                antes = len(registro())
                assert api.post(f"/pedidos/{pid}/respostas", json=corpo).status_code == 409
                assert len(registro()) == antes
                passou(7, "reinicio real; aprovacao retomada; somente sensiveis; reenvio 409 sem chamadas")

                reset()
                try:
                    admin.post("/admin/falhas", json={
                        "chat":{"modo":"indisponivel","vezes":3},
                        "nuvem":{"modo":"grava_e_falha","vezes":1},
                    }).raise_for_status()
                    renata = abrir("Admissao da Renata Duarte, analista de produto junior no time de Pagamentos.")
                    assert renata["situacao"] == "concluido"
                    conforme("renata.duarte","pagamentos","analista-de-produto","junior")
                    e = estado("renata.duarte")
                    assert all(c["registros"] == 1 for c in e["canais"])
                    assert all(a["atribuicoes"] == 1 for a in e["papeis_nuvem"])
                    chamadas = registro()
                    assert sum(i["sistema"] == "chat" and i["status"] == 503 for i in chamadas) == 3
                    assert any(i["sistema"] == "nuvem" and i["status"] == 504 for i in chamadas)
                    passou(8, "Renata conforme com falhas; uma atribuicao por recurso; zero duplicados")
                finally:
                    admin.post("/admin/falhas", json={
                        "chat":{"modo":"nenhum"}, "nuvem":{"modo":"nenhum"}
                    }).raise_for_status()

                reset()
                marcos_antes = estado("marcos.vieira")
                priscila_antes = estado("priscila.alencar")
                marcos = abrir("Desligamento do Marcos Vieira, ultimo dia 30/04.")
                assert marcos["situacao"] == "concluido"
                assert verificar("marcos.vieira","--desligado") == 0
                assert estado("priscila.alencar") == priscila_antes
                esperados = {("email","conta")} if marcos_antes["email"] else set()
                esperados |= {("github",t) for t in marcos_antes["times_github"]}
                esperados |= {("chat",c["canal"]) for c in marcos_antes["canais"]}
                esperados |= {("nuvem",a["papel"]) for a in marcos_antes["papeis_nuvem"]}
                assert {(a["sistema"],a["recurso"]) for a in marcos["acessos"]["revogados"]} == esperados
                passou(9, "Marcos sem acessos; Priscila intacta; apenas acessos existentes reportados")

                reset()
                try:
                    admin.post("/admin/falhas", json={
                        "email":{"modo":"indisponivel","vezes":2}
                    }).raise_for_status()
                    priscila = abrir("Desligamento da Priscila Alencar.")
                    assert priscila["situacao"] == "concluido"
                    assert verificar("priscila.alencar","--desligado") == 0
                    passou(10, "Priscila sem acessos apos duas indisponibilidades do email")
                finally:
                    admin.post("/admin/falhas", json={"email":{"modo":"nenhum"}}).raise_for_status()

                resposta = api.get(f"/pedidos/{pid}/trilha")
                resposta.raise_for_status()
                trilha = resposta.json()
                assert {"pedido_estruturado","decisao_gestor","chamada_sistema"} <= {i["etapa"] for i in trilha}
                assert any(i["etapa"] == "decisao_gestor" and i["detalhe"]["aprovado"] is True for i in trilha)
                assert all(set(i) == {"horario","etapa","detalhe"} for i in trilha)
                assert (RAIZ / "var" / "diretorio-consultas.log").stat().st_size > 0
                passou(11, "trilha persistente completa e consultas MCP registradas")
                print("FLUXO DO AVALIADOR: 11/11 OK", flush=True)
            finally:
                if processo:
                    processo.parar()
                admin.post("/admin/falhas", json={
                    s:{"modo":"nenhum"} for s in ("email","github","chat","nuvem")
                }).raise_for_status()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reinicio-manual", action="store_true",
                        help="Usar API existente e aguardar reinicio manual no passo 7.")
    argumentos = parser.parse_args()
    executar(argumentos.reinicio_manual)
