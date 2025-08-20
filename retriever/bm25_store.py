from rank_bm25 import BM25Okapi
from dataclasses import dataclass

@dataclass
class Doc:
    doc_id: str
    text: str
    meta: dict

class BM25Store:
    def __init__(self, docs: list[Doc]):
        self.docs = docs
        tokenized = [d.text.split() for d in docs]  # Week1: 简化空格分词
        self.bm25 = BM25Okapi(tokenized)

    def search(self, query: str, topk: int = 20):
        scores = self.bm25.get_scores(query.split())
        idxs = sorted(range(len(scores)), key=lambda i: -scores[i])[:topk]
        return [(self.docs[i], float(scores[i])) for i in idxs]
