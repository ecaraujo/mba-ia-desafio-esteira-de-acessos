"""Checklist estatico do passo 12, sem exibir credenciais locais."""

import ast
from importlib.metadata import version
from pathlib import Path
import re
import subprocess
import sys
import tomllib

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from packaging.version import Version

from esteira.config import RAIZ
from esteira.modelos import PedidoExtraido, PedidoPublico


def executar():
    manifesto = tomllib.loads((RAIZ / "pyproject.toml").read_text(encoding="utf-8"))
    adk = [d for d in manifesto["project"]["dependencies"] if d.startswith("google-adk==")]
    assert len(adk) == 1
    fixada = adk[0].split("==")[1]
    assert Version("2.2.0") <= Version(fixada) < Version("3")
    assert version("google-adk") == fixada
    print(f"PASSO 12: ADK fixado e instalado em {fixada}")

    def git(*args):
        return subprocess.run(
            ["git", *args], cwd=RAIZ, capture_output=True, text=True, check=True
        ).stdout

    assert not git("diff","--stat","9acdff9","--","dados","nimbus","testes").strip()
    assert not git("status","--porcelain","--","dados","nimbus","testes").strip()
    assert git("ls-files","-s","CLAUDE.md").startswith("120000 ")
    print("PASSO 12: pastas protegidas identicas a 9acdff9; symlink 120000")

    assert not git("ls-files","--",".env").strip()
    assert git("check-ignore",".env").strip() == ".env"
    exemplo = (RAIZ / ".env.example").read_text(encoding="utf-8")
    assert re.search(r"^GOOGLE_API_KEY=\s*$", exemplo, re.MULTILINE)
    chaves = subprocess.run(
        ["git","grep","--cached","-l","-E",r"AI[z]a[0-9A-Za-z_-]{35}"],
        cwd=RAIZ, capture_output=True,
    )
    assert chaves.returncode == 1, "Segredo potencial no indice ou erro ao verificar"
    print("PASSO 12: .env ignorado; exemplo sem chave; indice sem chave Gemini")

    arquivos = [*RAIZ.joinpath("esteira").rglob("*.py"),
                *RAIZ.joinpath("scripts").rglob("*.py")]
    for arquivo in arquivos:
        texto = arquivo.read_text(encoding="utf-8")
        arvore = ast.parse(texto, filename=str(arquivo))
        for no in ast.walk(arvore):
            if isinstance(no, ast.Import):
                assert not any(n.name.split(".")[0] == "nimbus" for n in no.names), arquivo
            elif isinstance(no, ast.ImportFrom):
                assert not (no.module or "").startswith("nimbus"), arquivo
        assert ("diretorio" + ".json") not in texto, arquivo
    assert "acessos" not in PedidoExtraido.model_fields
    assert "email" not in PedidoExtraido.model_fields
    assert set(PedidoPublico.model_fields) == {
        "pedido_id","situacao","pendencia","pedido","acessos"
    }
    print("PASSO 12: sem import proibido ou leitura do diretorio; schema sem email/acessos")

    readme = (RAIZ / "README.md").read_text(encoding="utf-8")
    assert re.findall(r"^## (.+)$", readme, re.MULTILINE) == [
        "Arquitetura","Garantias","Como rodar"
    ]
    for alvo in re.findall(r"\[[^\]]+\]\(([^)]+)\)", readme):
        if not alvo.startswith(("https://","http://")):
            assert (RAIZ / alvo).is_file(), alvo
    simbolos = set()
    for arquivo in arquivos:
        simbolos.update(no.name for no in ast.walk(ast.parse(arquivo.read_text(encoding="utf-8")))
                        if isinstance(no, (ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)))
    exigidos = {
        "construir_workflow","preparar_catalogo","registrar_extracao","validar",
        "calcular_politica","pedir_aprovacao","prov_sensiveis","calcular_revogacao",
        "concluir","calcular_acessos","separar_sensiveis","derivar_email",
        "universo_revogacao","criar","revogar","executar_com_retentativa",
        "AuditoriaPlugin","Servico","Repositorio","sobrepostos",
    }
    assert exigidos <= simbolos, exigidos - simbolos
    print("PASSO 12: tres secoes do README; caminhos e simbolos existem")
    print("CHECKLIST DA ENTREGA: OK")


if __name__ == "__main__":
    executar()
