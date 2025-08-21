# pipeline/answer_template.py
from typing import List, Tuple
from retriever.bm25_store import Doc

def short_quote(text: str, n: int = 80) -> str:
    t = text.replace("\n", " ").strip()
    return t[:n] + ("…" if len(t) > n else "")

def build_answer(intent_label: str, question: str, hits: List[Tuple[Doc, float]], max_quote_len=80) -> tuple[str, list]:
    if not hits:
        ans = (
            "抱歉，未检索到直接依据。为避免误导，请提供更具体信息（产品名称、就诊/事故资料、发生时间），"
            "将转人工审核。"
        )
        return ans, []

    main_doc, _ = hits[0]
    cites = [{"doc_id": d.doc_id, "quote": short_quote(d.text, max_quote_len)} for d, _ in hits]

    # 根据不同意图生成个性化回答
    if intent_label == "amount_promise":
        answer = (
            "关于赔付金额/比例，需以条款与实际审核为准，无法承诺具体结果。"
            f"关键依据见 [clause:{main_doc.doc_id}]。"
        )
        return answer, cites
    
    elif intent_label == "materials":
        # 材料相关问题
        answer = (
            f"关于您询问的材料要求，根据相关条款："
            f"[clause:{main_doc.doc_id}] {short_quote(main_doc.text, max_quote_len)}。"
            "建议您准备完整的相关证明材料，具体要求请以最终审核为准。"
        )
        return answer, cites
    
    elif intent_label == "deadline":
        # 时效相关问题
        answer = (
            f"关于时效要求，依据相关条款："
            f"[clause:{main_doc.doc_id}] {short_quote(main_doc.text, max_quote_len)}。"
            "请注意及时报案和提交材料，避免超过规定期限。"
        )
        return answer, cites
    
    elif intent_label == "coverage_scope":
        # 保障范围相关问题
        relevant_quotes = [short_quote(d.text, max_quote_len) for d, _ in hits[:2]]
        answer = (
            f"关于您询问的保障范围，根据条款规定："
            f"[clause:{main_doc.doc_id}] {relevant_quotes[0]}。"
        )
        if len(relevant_quotes) > 1:
            answer += f" 另外参考 [clause:{hits[1][0].doc_id}] {relevant_quotes[1]}。"
        answer += " 具体是否在保障范围内，需结合实际情况和完整条款进行判断。"
        return answer, cites
    
    else:
        # 其他意图：根据问题关键词动态生成
        question_lower = question.lower()
        if any(word in question_lower for word in ["如何", "怎么", "流程", "步骤"]):
            answer = (
                f"关于您询问的流程，根据相关规定："
                f"[clause:{main_doc.doc_id}] {short_quote(main_doc.text, max_quote_len)}。"
                "建议您按照条款要求操作，如有疑问可咨询客服。"
            )
        elif any(word in question_lower for word in ["什么", "哪些", "包括"]):
            answer = (
                f"根据条款内容："
                f"[clause:{main_doc.doc_id}] {short_quote(main_doc.text, max_quote_len)}。"
                "以上信息供参考，具体以条款和审核结果为准。"
            )
        else:
            # 默认回答
            answer = (
                f"针对您的问题，相关条款规定："
                f"[clause:{main_doc.doc_id}] {short_quote(main_doc.text, max_quote_len)}。"
                "如需更详细信息，请提供具体情况以便准确判断。"
            )
        return answer, cites