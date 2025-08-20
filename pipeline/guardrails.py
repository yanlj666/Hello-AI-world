import re

def has_banned(text: str, patterns: list[str]) -> bool:
    return any(re.search(p, text) for p in patterns)

def enforce_citation(answer: str, required=True) -> bool:
    # Week1: 最小规则 -> 必须出现 [clause:xxx]
    return (not required) or ("[clause:" in answer and "]" in answer)
