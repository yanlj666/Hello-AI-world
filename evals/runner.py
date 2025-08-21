import json, os, glob
from pathlib import Path

EVAL_PATH = Path("data/eval/eval_static.jsonl")

def load_jsonl(p: Path):
    with open(p, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                yield json.loads(line)

def main():
    if not EVAL_PATH.exists():
        print("❌ 未找到评测集：", EVAL_PATH)
        return
    rows = list(load_jsonl(EVAL_PATH))
    print(f"✅ 评测样本数：{len(rows)} 条")
    print("🧪 Week1 是占位 runner：后续将接入检索、模型调用、指标统计。")
    print("📄 示例样本：", rows[0] if rows else None)

if __name__ == "__main__":
    main()
