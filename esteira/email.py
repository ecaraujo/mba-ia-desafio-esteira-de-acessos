import unicodedata


def derivar_email(nome: str) -> str:
    normalizado = unicodedata.normalize("NFKD", nome).encode("ascii", "ignore").decode()
    partes = normalizado.lower().split()
    if len(partes) < 2:
        raise ValueError("Informe nome e sobrenome para derivar o e-mail.")
    return f"{partes[0]}.{partes[-1]}@nimbus.dev"
