"""Model runners. Local open models on an ordinary CPU, or any OpenAI-compatible API."""
import json
import os
import time
import urllib.request

LOCAL = {
    "qwen1.5-4b": ("2024-02", "Qwen/Qwen1.5-4B-Chat-GGUF", "qwen1_5-4b-chat-q4_k_m.gguf", ""),
    "qwen2.5-3b": ("2024-09", "Qwen/Qwen2.5-3B-Instruct-GGUF", "qwen2.5-3b-instruct-q4_k_m.gguf", ""),
    "qwen3-4b": ("2025-04", "Qwen/Qwen3-4B-GGUF", "Qwen3-4B-Q4_K_M.gguf", "<think>\n\n</think>\n\n"),
    "qwen3.5-4b": ("2026-03", "unsloth/Qwen3.5-4B-GGUF", "Qwen3.5-4B-Q4_K_M.gguf", "<think>\n\n</think>\n\n"),
}
DIR = os.environ.get("EATENYET_MODELS", os.path.expanduser("~/.cache/eatenyet"))


class Local:
    """Same maker, about the same size, same machine, temperature 0: only the release date changes."""

    def __init__(self, name):
        from llama_cpp import Llama
        date, repo, f, self.prefix = LOCAL[name]
        self.name, self.date, path = name, date, os.path.join(DIR, f)
        if not os.path.exists(path):
            os.makedirs(DIR, exist_ok=True)
            urllib.request.urlretrieve(f"https://huggingface.co/{repo}/resolve/main/{f}", path + ".part")
            os.rename(path + ".part", path)
        self.llm = Llama(path, n_ctx=4096, n_batch=512, n_threads=os.cpu_count(), seed=0, verbose=False)

    def ask(self, prompt, schema=None, max_tokens=700):
        from llama_cpp import LlamaGrammar
        g = LlamaGrammar.from_json_schema(json.dumps(schema), verbose=False) if schema else None
        text = f"<|im_start|>system\nYou are a careful venture finance analyst.<|im_end|>\n<|im_start|>user\n{prompt}<|im_end|>\n<|im_start|>assistant\n{self.prefix}"
        t = time.time()
        r = self.llm.create_completion(text, max_tokens=max_tokens, temperature=0, stop=["<|im_end|>"], grammar=g)
        return {"text": r["choices"][0]["text"], "in": r["usage"]["prompt_tokens"], "out": r["usage"]["completion_tokens"], "seconds": round(time.time() - t, 1)}


class API:
    """Set EATENYET_URL (…/v1/chat/completions) and EATENYET_KEY, then use the provider's model name."""

    def __init__(self, name):
        self.name, self.date = name, os.environ.get("EATENYET_DATE", "")

    def ask(self, prompt, schema=None, max_tokens=700):
        body = {"model": self.name, "max_tokens": max_tokens if schema else 8000, "messages": [{"role": "user", "content": prompt}]}
        if schema:
            body["response_format"] = {"type": "json_schema", "json_schema": {"name": "terms", "schema": schema}}
        req = urllib.request.Request(os.environ["EATENYET_URL"], data=json.dumps(body).encode(),
                                     headers={"Authorization": "Bearer " + os.environ["EATENYET_KEY"], "Content-Type": "application/json"})
        t = time.time()
        with urllib.request.urlopen(req, timeout=300) as r:
            d = json.load(r)
        return {"text": d["choices"][0]["message"]["content"], "in": d["usage"]["prompt_tokens"], "out": d["usage"]["completion_tokens"], "seconds": round(time.time() - t, 1)}


def load(name):
    return Local(name) if name in LOCAL else API(name)
