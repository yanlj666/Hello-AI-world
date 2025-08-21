# service/api.py
from fastapi import FastAPI
from pydantic import BaseModel
from time import time
from pathlib import Path
import yaml
import logging

from pipeline.simple_classifier import classify_intent
from retriever.bm25_store import BM25Store
from pipeline.answer_template import build_answer
from pipeline.guardrails import apply_guardrails

# 配置日志记录
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Claims Agent (RAG Minimal)",
    # 确保正确处理UTF-8编码
    openapi_url="/openapi.json",
    docs_url="/docs",
    redoc_url="/redoc"
)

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
    
    # 记录查询日志
    logger.info(f"收到查询请求: {q.question[:50]}...")

    try:
        # 1) 分类
        intent = classify_intent(q.question)
        logger.info(f"意图分类结果: {intent.label} (置信度: {intent.confidence:.3f})")

        # 2) 检索（Top-K）
        topk = CONFIG.get("retrieval", {}).get("bm25_topk", 5)
        min_score = CONFIG.get("retrieval", {}).get("min_score", 0.0)
        
        retrieval_start = time()
        hits = STORE.search_topk(q.question, topk=topk)
        
        # 应用最小分数过滤
        if min_score > 0.0:
            hits = [(doc, score) for doc, score in hits if score >= min_score]
        
        retrieval_time = (time() - retrieval_start) * 1000
        
        logger.info(f"检索完成: 找到 {len(hits)} 个相关文档，耗时 {retrieval_time:.2f}ms")

        # 3) 模板生成
        max_quote_len = CONFIG.get("templates", {}).get("max_quote_len", 80)
        answer_text, citations = build_answer(intent.label, q.question, hits, max_quote_len=max_quote_len)

        # 4) 合规检查
        enforce = CONFIG.get("guardrails", {}).get("enforce_citation", True)
        banned = CONFIG.get("guardrails", {}).get("banned_patterns", [])
        answer_text, flags = apply_guardrails(answer_text, enforce=enforce, banned=banned)
        
        total_latency = int((time()-t0)*1000)
        logger.info(f"查询处理完成，总耗时: {total_latency}ms")

        return {
            "answer": answer_text,
            "citations": citations[:3],   # 控制返回证据数量
            "flags": flags | {"intent": intent.label, "intent_conf": intent.confidence},
            "latency_ms": total_latency,
            "retrieval_latency_ms": int(retrieval_time),
            "trace_id": "demo-" + str(int(t0*1000))
        }
    except Exception as e:
        logger.error(f"查询处理失败: {str(e)}")
        return {
            "answer": "抱歉，系统暂时无法处理您的查询，请稍后重试。",
            "citations": [],
            "flags": {"error": True, "message": str(e)},
            "latency_ms": int((time()-t0)*1000),
            "trace_id": "error-" + str(int(t0*1000))
        }

@app.get("/stats")
def get_stats():
    """获取系统性能统计信息"""
    if STORE:
        perf_stats = STORE.get_performance_stats()
        
        # 获取词汇表大小
        vocab_size = "N/A"
        if hasattr(STORE.bm25, 'corpus_size'):
            vocab_size = STORE.bm25.corpus_size
        elif hasattr(STORE.bm25, 'idf') and hasattr(STORE.bm25.idf, '__len__'):
            vocab_size = len(STORE.bm25.idf)
        
        return {
            "bm25_performance": perf_stats,
            "total_documents": len(STORE.docs),
            "vocabulary_size": vocab_size,
            "bm25_parameters": {"k1": STORE.k1, "b": STORE.b}
        }
    return {"error": "BM25Store not initialized"}

@app.post("/optimize")
def optimize_bm25():
    """优化BM25参数"""
    if STORE:
        try:
            # 使用一些示例查询进行参数优化
            sample_queries = [
                "报案时效",
                "需要准备什么材料",
                "理赔流程",
                "保险责任范围"
            ]
            
            logger.info("开始BM25参数优化...")
            old_k1, old_b = STORE.k1, STORE.b
            
            # 执行参数优化
            STORE.optimize_parameters(sample_queries)
            
            new_k1, new_b = STORE.k1, STORE.b
            logger.info(f"BM25参数优化完成: k1 {old_k1:.3f} -> {new_k1:.3f}, b {old_b:.3f} -> {new_b:.3f}")
            
            return {
                "success": True,
                "old_params": {"k1": old_k1, "b": old_b},
                "new_params": {"k1": new_k1, "b": new_b},
                "message": "BM25参数优化完成"
            }
        except Exception as e:
            logger.error(f"BM25参数优化失败: {str(e)}")
            return {"success": False, "error": str(e)}
    return {"success": False, "error": "BM25Store not initialized"}

@app.post("/clear-cache")
def clear_cache():
    """清理缓存"""
    if STORE:
        try:
            STORE.clear_cache()
            logger.info("缓存清理完成")
            return {"success": True, "message": "缓存已清理"}
        except Exception as e:
            logger.error(f"缓存清理失败: {str(e)}")
            return {"success": False, "error": str(e)}
    return {"success": False, "error": "BM25Store not initialized"}
