from dataclasses import dataclass
import time, hashlib, json, os
from loguru import logger

@dataclass
class CallConfig:
    provider: str
    temperature: float
    top_p: float
    timeout_s: int
    max_tokens: int
    seed: int

class ModelCaller:
    def __init__(self, cfg: CallConfig, cache_dir="logs/cache"):
        self.cfg = cfg
        os.makedirs(cache_dir, exist_ok=True)
        self.cache_dir = cache_dir

    def _cache_key(self, prompt: str) -> str:
        m = hashlib.md5((self.cfg.provider + prompt + str(self.cfg.seed)).encode())
        return m.hexdigest()

    def __call__(self, system: str, user: str) -> dict:
        # Week1: 仅返回占位，后续再接 SDK/HTTP
        prompt = f"[SYS]{system}\n[USR]{user}"
        key = self._cache_key(prompt)
        cache_path = f"{self.cache_dir}/{key}.json"
        if os.path.exists(cache_path):
            return json.load(open(cache_path, "r", encoding="utf-8"))

        t0 = time.time()
        output_text = "<MODEL_OUTPUT_PLACEHOLDER>"
        latency = int((time.time() - t0) * 1000)

        resp = {"text": output_text, "latency_ms": latency, "provider": self.cfg.provider}
        json.dump(resp, open(cache_path, "w", encoding="utf-8"), ensure_ascii=False)
        logger.info(f"model_call provider={self.cfg.provider} latency_ms={latency}")
        return resp
