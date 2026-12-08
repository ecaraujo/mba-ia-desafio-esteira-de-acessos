import os
from pathlib import Path

from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parents[1]
load_dotenv(RAIZ / ".env")

MODELO = os.getenv("ESTEIRA_MODELO", "gemini-3.5-flash-lite")
SISTEMAS_URL = os.getenv("NIMBUS_SISTEMAS_URL", "http://localhost:8100")
DIRETORIO_URL = os.getenv("NIMBUS_DIRETORIO_URL", "http://localhost:8765/mcp")
BANCO = RAIZ / "var" / "esteira.db"
BANCO_SESSOES = RAIZ / "var" / "sessoes-adk.db"
