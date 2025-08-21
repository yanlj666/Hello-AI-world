# retriever/bm25_store.py
import json
from rank_bm25 import BM25Okapi
from dataclasses import dataclass
from typing import List, Tuple

@dataclass
class Doc:
    doc_id: str
    text: str
    meta: dict

class BM25Store:
    def __init__(self, docs: List[Doc]):
        self.docs = docs
        tokenized = [self._tok(d.text) for d in docs]
        self.bm25 = BM25Okapi(tokenized)

    def _tok(self, s: str) -> List[str]:
        # 简化：空格/标点分词，后续可接中文分词
        import re
        s = re.sub(r"[^\w\u4e00-\u9fff]+", " ", s)
        return s.split()

    @classmethod
    def from_jsonl(cls, path: str) -> "BM25Store":
        docs = []
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                if not line.strip(): continue
                j = json.loads(line)
                docs.append(Doc(j["doc_id"], j["text"], j.get("meta", {})))
        return cls(docs)

    def search_topk(self, query: str, topk: int = 5) -> List[Tuple[Doc, float]]:
        scores = self.bm25.get_scores(self._tok(query))
        idxs = sorted(range(len(scores)), key=lambda i: -scores[i])[:topk]
        return [(self.docs[i], float(scores[i])) for i in idxs]

    def search(self, query: str, topk: int = 20):
        scores = self.bm25.get_scores(query.split())
        idxs = sorted(range(len(scores)), key=lambda i: -scores[i])[:topk]
        return [(self.docs[i], float(scores[i])) for i in idxs]
