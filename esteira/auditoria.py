from esteira.repositorio import Repositorio


def registrar(repositorio: Repositorio, pedido_id: str, etapa: str, detalhe):
    repositorio.registrar(pedido_id, etapa, detalhe)
