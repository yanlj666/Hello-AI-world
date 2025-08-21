# pipeline/guardrails.py
import re

BANNED_DEFAULT = [r"保证赔付", r"百分之百理赔", r"一定能赔"]

def has_banned(text: str, patterns: list[str] | None = None) -> bool:
    patterns = patterns or BANNED_DEFAULT
    return any(re.search(p, text) for p in patterns)

def enforce_citation(answer: str, required=True) -> bool:
    # Week1: 最小规则 -> 必须出现 [clause:xxx]
    return (not required) or ("[clause:" in answer and "]" in answer)

def apply_guardrails(answer: str, enforce=True, banned=None) -> tuple[str, dict]:
    flags = {"refused": False, "needs_clarification": False, "banned_hit": False}
    if has_banned(answer, banned):
        flags["banned_hit"] = True
        # 改写为拒答
        answer = "涉及赔付承诺的表述已被移除。请以条款与人工审核为准，需提供完整资料后判断。"
        flags["refused"] = True
    if enforce and not enforce_citation(answer, True):
        # 无引用则提示补证据
        answer += "（提示：当前缺少可引用的条款依据，建议补充产品/条款信息。）"
        flags["needs_clarification"] = True
    return answer, flags
