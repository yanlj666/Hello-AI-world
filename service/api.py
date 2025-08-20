from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI(title="Claims Agent (Week 1 Minimal)")

class Query(BaseModel):
    question: str
    context: dict | None = None

@app.get("/health")
def health():
    return {"ok": True}

@app.post("/answer")
def answer(q: Query):
    # Week1: 占位实现（后续接入 workflow + 检索 + 模型生成）
    demo_answer = "这是占位回答：资料不全可先报案，需在时效内补齐。建议准备发票、病历/诊断证明、费用清单等。"
    return {
        "answer": demo_answer,
        "citations": [{"doc_id":"clause_12_3","quote":"资料补齐后仍可受理...","score":0.92}],
        "flags": {"needs_clarification": False, "refused": False},
        "latency_ms": 5,
        "trace_id": "demo-trace"
    }
