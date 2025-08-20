def char_f1(pred: str, gold: str):
    ps, gs = list(pred), list(gold)
    inter = sum((min(ps.count(c), gs.count(c)) for c in set(ps+gs)))
    if len(ps)==0 or len(gs)==0: return 0.0
    p = inter / len(ps); r = inter / len(gs)
    return 0.0 if (p+r)==0 else 2*p*r/(p+r)
