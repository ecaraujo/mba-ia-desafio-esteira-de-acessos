import json
from typing import Literal, TypedDict

from esteira.config import RAIZ

Sistema = Literal["email", "github", "chat", "nuvem"]


class Acesso(TypedDict):
    sistema: Sistema
    recurso: str


def _carregar():
    return json.loads((RAIZ / "dados" / "politica.json").read_text(encoding="utf-8"))


def _unir(blocos) -> list[Acesso]:
    recursos: set[tuple[Sistema, str]] = set()
    campos: dict[str, Sistema] = {
        "times_github": "github", "canais": "chat", "papeis_nuvem": "nuvem",
    }
    for bloco in blocos:
        if bloco.get("email"):
            recursos.add(("email", "conta"))
        for campo, sistema in campos.items():
            recursos.update((sistema, recurso) for recurso in bloco.get(campo, []))
    return [{"sistema": s, "recurso": r} for s, r in sorted(recursos)]


def calcular_acessos(time: str, nivel: str) -> list[Acesso]:
    politica = _carregar()
    return _unir([
        politica["todos"], politica["por_time"][time], politica["por_nivel"][nivel],
    ])


def separar_sensiveis(acessos: list[Acesso]) -> tuple[list[Acesso], list[Acesso]]:
    sensiveis = _unir([_carregar()["sensiveis"]])
    return (
        [a for a in acessos if a not in sensiveis],
        [a for a in acessos if a in sensiveis],
    )


def universo_revogacao() -> list[Acesso]:
    politica = _carregar()
    return _unir([
        politica["todos"], *politica["por_time"].values(),
        *politica["por_nivel"].values(), politica["sensiveis"],
    ])
