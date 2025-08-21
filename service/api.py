# service/api.py
from fastapi import FastAPI
from pydantic import BaseModel
from time import time
from pathlib import Path
import yaml

from pipeline.simple_classifier import classify_intent
from retriever.bm25_store import BM25Store
from pipeline.answer_template import build_answer
from pipeline.guardrails import apply_guardrails

app = FastAPI(title="Claims Agent (RAG Minimal)")

class Query(BaseModel):
    question: str
    context: dict | None = None

# ---- 启动时加载配置与索引 ----
CONFIG = {}
STORE = None

def load_config():
    cfg_p = Path("config/settings.yaml")
    if cfg_p.exists():
        with open(cfg_p, "r", encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    return {}

def load_store():
    path = "data/chunks/clauses.current.jsonl"
    if not Path(path).exists():
        raise RuntimeError(f"未找到检索语料：{path}，请先运行清洗脚本。")
    return BM25Store.from_jsonl(path)

CONFIG = load_config()
STORE = load_store()

@app.get("/health")
def health():
    return {"ok": True, "docs": len(STORE.docs) if STORE else 0}

@app.post("/answer")
def answer(q: Query):
    t0 = time()

    # 1) 分类
    intent = classify_intent(q.question)

    # 2) 检索（Top-K）
    topk = CONFIG.get("retrieval", {}).get("bm25_topk", 5)
    hits = STORE.search_topk(q.question, topk=topk)

    # 3) 模板生成
    max_quote_len = CONFIG.get("templates", {}).get("max_quote_len", 80)
    answer_text, citations = build_answer(intent.label, q.question, hits, max_quote_len=max_quote_len)

    # 4) 合规检查
    enforce = CONFIG.get("guardrails", {}).get("enforce_citation", True)
    banned = CONFIG.get("guardrails", {}).get("banned_patterns", [])
    answer_text, flags = apply_guardrails(answer_text, enforce=enforce, banned=banned)

    return {
        "answer": answer_text,
        "citations": citations[:3],   # 控制返回证据数量
        "flags": flags | {"intent": intent.label, "intent_conf": intent.confidence},
        "latency_ms": int((time()-t0)*1000),
        "trace_id": "demo-" + str(int(t0*1000))
    }
