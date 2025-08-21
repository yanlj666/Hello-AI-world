# pipeline/simple_classifier.py
from dataclasses import dataclass

@dataclass
class Intent:
    label: str    # coverage_scope / materials / deadline / amount_promise / other
    confidence: float

RULES = {
    "materials": ["材料", "资料", "凭证", "清单", "发票", "病历", "诊断", "提供", "哪些", "需要", "准备", "文件", "证明", "单据"],
    "deadline": ["时效", "天内", "期限", "多久", "几天", "报案", "逾期", "限制", "时间", "及时", "延误", "超时"],
    "coverage_scope": ["能报", "能赔", "是否赔", "保障范围", "免赔", "责任", "除外", "还能", "可以", "不全", "缺少", "遗漏"],
    "amount_promise": ["赔多少", "一定赔", "百分之百", "全额", "必须赔", "多少钱", "赔偿金额", "能赔", "赔付"],
}

def classify_intent(q: str) -> Intent:
    q = (q or "").lower()
    scores = {k:0 for k in RULES}
    for label, kws in RULES.items():
        scores[label] = sum(1 for kw in kws if kw in q)
    label = max(scores, key=scores.get)
    conf = scores[label] / max(1, sum(scores.values()))
    if sum(scores.values()) == 0: 
        return Intent("other", 0.0)
    return Intent(label, conf)