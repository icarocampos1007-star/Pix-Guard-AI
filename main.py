"""
PixGuard AI - Backend simplificado (arquivo único)
Stack: FastAPI + SQLite (biblioteca padrão do Python, sem instalar nada além do FastAPI/Uvicorn)

Rodar:  uvicorn main:app --reload --port 8000
Docs:   http://localhost:8000/docs
"""
import sqlite3
import time
from typing import Literal

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

DB_PATH = "pixguard.db"
TAXAS = {"BRL": 1.0, "USD": 5.10, "EUR": 5.45}

app = FastAPI(title="PixGuard AI", version="2.0")

# CORS: libera localhost e os domínios de preview/publicação do Lovable
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"https?://(localhost(:\d+)?|127\.0\.0\.1(:\d+)?|.*\.lovable\.app|.*\.lovableproject\.com|.*\.lovable\.dev)",
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------- Banco de dados (SQLite) ----------
def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


@app.on_event("startup")
def init_db():
    with db() as conn:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS contas_suspeitas ("
            "pix_key TEXT PRIMARY KEY, motivo TEXT)"
        )
        # Dados de exemplo (conta laranja / lavagem)
        conn.executemany(
            "INSERT OR IGNORE INTO contas_suspeitas VALUES (?, ?)",
            [
                ("laranja@pix.com", "Conta recente com múltiplos recebimentos"),
                ("11999999999", "Ligada a ciclo de lavagem"),
                ("00011122233", "Denúncia de golpe"),
            ],
        )


def conta_suspeita(pix_key: str) -> bool:
    with db() as conn:
        row = conn.execute(
            "SELECT 1 FROM contas_suspeitas WHERE pix_key = ?", (pix_key.strip().lower(),)
        ).fetchone()
    return row is not None


# ---------- Modelos (Pydantic) ----------
class RiskRequest(BaseModel):
    pixKey: str = Field(min_length=1)
    amount: float = Field(gt=0)
    currency: Literal["BRL", "USD", "EUR"] = "BRL"
    typingAnomaly: bool = False
    graphRisk: bool = False  # "Destino suspeito" vindo do simulador do frontend


class RiskResponse(BaseModel):
    status: Literal["Aprovado", "Desafio (Liveness)", "Bloqueado"]
    riskScore: int
    convertedBRL: float
    latencyMs: float


# ---------- Endpoint ----------
@app.post("/api/v1/risk-analysis", response_model=RiskResponse)
def risk_analysis(req: RiskRequest):
    inicio = time.perf_counter()

    score = 10
    if req.typingAnomaly:
        score += 30
    if req.graphRisk:
        score += 40
    if conta_suspeita(req.pixKey):
        score += 30
    score = min(score, 100)

    if score >= 70:
        status = "Bloqueado"
    elif score >= 40:
        status = "Desafio (Liveness)"
    else:
        status = "Aprovado"

    return RiskResponse(
        status=status,
        riskScore=score,
        convertedBRL=round(req.amount * TAXAS[req.currency], 2),
        latencyMs=round((time.perf_counter() - inicio) * 1000, 2),
    )


@app.get("/health")
def health():
    return {"ok": True}