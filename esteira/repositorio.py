from contextlib import contextmanager
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
from uuid import uuid4

from esteira.config import BANCO
from esteira.politica import Acesso


class PedidoNaoEncontrado(Exception):
    pass


class PendenciaNaoEncontrada(Exception):
    pass


class Repositorio:
    def __init__(self, banco: Path = BANCO):
        self.banco = banco
        banco.parent.mkdir(parents=True, exist_ok=True)
        with self.conectar() as con:
            con.execute("PRAGMA journal_mode=WAL")
            con.executescript("""
                CREATE TABLE IF NOT EXISTS pedidos (
                    id TEXT PRIMARY KEY, texto TEXT NOT NULL,
                    invocation_id TEXT, situacao TEXT NOT NULL,
                    pedido_json TEXT, acessos_json TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS pendencias (
                    id TEXT PRIMARY KEY, pedido_id TEXT NOT NULL,
                    payload_json TEXT NOT NULL, aberta INTEGER NOT NULL
                );
                CREATE UNIQUE INDEX IF NOT EXISTS pendencia_aberta
                    ON pendencias(pedido_id) WHERE aberta = 1;
                CREATE TABLE IF NOT EXISTS trilha (
                    seq INTEGER PRIMARY KEY AUTOINCREMENT,
                    pedido_id TEXT NOT NULL, horario TEXT NOT NULL,
                    etapa TEXT NOT NULL, detalhe_json TEXT NOT NULL
                );
            """)

    @contextmanager
    def conectar(self):
        con = sqlite3.connect(self.banco, timeout=30)
        con.row_factory = sqlite3.Row
        try:
            with con:
                yield con
        finally:
            con.close()

    def criar(self, texto: str) -> str:
        pedido_id = str(uuid4())
        with self.conectar() as con:
            con.execute(
                "INSERT INTO pedidos VALUES (?, ?, NULL, ?, NULL, ?)",
                (pedido_id, texto, "aguardando_resposta",
                 json.dumps({"criados": [], "revogados": []})),
            )
        return pedido_id

    def obter(self, pedido_id: str) -> dict:
        with self.conectar() as con:
            linha = con.execute("SELECT * FROM pedidos WHERE id=?", (pedido_id,)).fetchone()
            if linha is None:
                raise PedidoNaoEncontrado(pedido_id)
            pendencia = con.execute(
                "SELECT payload_json FROM pendencias WHERE pedido_id=? AND aberta=1",
                (pedido_id,),
            ).fetchone()
        return {
            "pedido_id": pedido_id, "situacao": linha["situacao"],
            "pendencia": json.loads(pendencia[0]) if pendencia else None,
            "pedido": json.loads(linha["pedido_json"]) if linha["pedido_json"] else None,
            "acessos": json.loads(linha["acessos_json"]),
        }

    def invocacao(self, pedido_id: str) -> str | None:
        self.obter(pedido_id)
        with self.conectar() as con:
            return con.execute(
                "SELECT invocation_id FROM pedidos WHERE id=?", (pedido_id,)
            ).fetchone()[0]

    def atualizar(self, pedido_id: str, *, pedido=None, situacao=None, invocation_id=None):
        self.obter(pedido_id)
        valores = {
            "pedido_json": json.dumps(pedido, ensure_ascii=False) if pedido is not None else None,
            "situacao": situacao, "invocation_id": invocation_id,
        }
        with self.conectar() as con:
            for campo, valor in valores.items():
                if valor is not None:
                    con.execute(f"UPDATE pedidos SET {campo}=? WHERE id=?", (valor, pedido_id))

    def adicionar_acesso(self, pedido_id: str, grupo: str, acesso: Acesso):
        with self.conectar() as con:
            con.execute("BEGIN IMMEDIATE")
            linha = con.execute(
                "SELECT acessos_json FROM pedidos WHERE id=?", (pedido_id,)
            ).fetchone()
            if linha is None:
                raise PedidoNaoEncontrado(pedido_id)
            acessos = json.loads(linha[0])
            if acesso not in acessos[grupo]:
                acessos[grupo].append(acesso)
            con.execute("UPDATE pedidos SET acessos_json=? WHERE id=?",
                        (json.dumps(acessos), pedido_id))

    def abrir_pendencia(self, pedido_id: str, payload: dict):
        with self.conectar() as con:
            con.execute(
                "INSERT INTO pendencias VALUES (?, ?, ?, 1)",
                (payload["id"], pedido_id, json.dumps(payload, ensure_ascii=False)),
            )
            con.execute("UPDATE pedidos SET situacao=? WHERE id=?",
                        ("aguardando_resposta", pedido_id))

    def consumir_pendencia(self, pedido_id: str, pendencia_id: str):
        self.obter(pedido_id)
        with self.conectar() as con:
            cursor = con.execute(
                "UPDATE pendencias SET aberta=0 WHERE id=? AND pedido_id=? AND aberta=1",
                (pendencia_id, pedido_id),
            )
            if cursor.rowcount != 1:
                raise PendenciaNaoEncontrada(pendencia_id)

    def reabrir_pendencia_rh(self, pedido_id: str, pendencia_id: str, detalhe: dict) -> bool:
        with self.conectar() as con:
            con.execute("BEGIN IMMEDIATE")
            iniciou_acessos = con.execute(
                "SELECT 1 FROM trilha WHERE pedido_id=? AND etapa IN ('politica', 'revogacao') LIMIT 1",
                (pedido_id,),
            ).fetchone()
            if iniciou_acessos:
                return False
            con.execute("UPDATE pendencias SET aberta=1 WHERE pedido_id=? AND id=?",
                        (pedido_id, pendencia_id))
            # O interrupt original já foi respondido. NULL indica nova interpretação.
            con.execute("UPDATE pedidos SET situacao='aguardando_resposta', invocation_id=NULL WHERE id=?",
                        (pedido_id,))
            self._inserir_evento(con, pedido_id, "pendencia_reaberta",
                                 {"pendencia_id": pendencia_id, **detalhe})
            return True

    def falhar(self, pedido_id: str, detalhe: dict):
        with self.conectar() as con:
            con.execute("UPDATE pendencias SET aberta=0 WHERE pedido_id=? AND aberta=1", (pedido_id,))
            con.execute("UPDATE pedidos SET situacao='falhou' WHERE id=?", (pedido_id,))
            self._inserir_evento(con, pedido_id, "falha", detalhe)

    def _inserir_evento(self, con, pedido_id, etapa, detalhe):
        con.execute("INSERT INTO trilha(pedido_id,horario,etapa,detalhe_json) VALUES (?,?,?,?)",
                    (pedido_id, datetime.now(timezone.utc).isoformat(), etapa,
                     json.dumps(detalhe, ensure_ascii=False)))

    def registrar(self, pedido_id: str, etapa: str, detalhe):
        with self.conectar() as con:
            self._inserir_evento(con, pedido_id, etapa, detalhe)

    def trilha(self, pedido_id: str):
        self.obter(pedido_id)
        with self.conectar() as con:
            linhas = con.execute(
                "SELECT horario,etapa,detalhe_json FROM trilha WHERE pedido_id=? ORDER BY seq",
                (pedido_id,),
            ).fetchall()
        return [{"horario": l[0], "etapa": l[1], "detalhe": json.loads(l[2])} for l in linhas]
