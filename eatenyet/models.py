"""Model runners. Local open models on an ordinary CPU, or any OpenAI-compatible API."""
import json
import os
import re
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
        self.llm = Llama(path, n_ctx=3072, n_batch=512, n_threads=os.cpu_count(), seed=0, verbose=False)
        self.stops = set(self.llm.tokenize(b"<|im_end|>", add_bos=False, special=True))

    def _eval(self, text, special=False):
        ids = self.llm.tokenize(text.encode(), add_bos=False, special=special)
        self.llm.eval(ids)
        return len(ids)

    def open(self, document):
        """Read the document once and remember that state. Every later question starts from here."""
        self.llm.reset()
        t = time.time()
        n = self._eval("<|im_start|>system\nYou are a careful venture finance analyst.<|im_end|>\n<|im_start|>user\n" + document, special=True)
        self.state = self.llm.save_state()
        return {"in": n, "seconds": round(time.time() - t, 1)}

    def fill(self, question, keys, limit=28):
        """Code writes the form; the model writes only the values. It never spends a token on braces or field names."""
        self.llm.load_state(self.state)
        t = time.time()
        n, out, vals = self._eval(question + "<|im_end|>\n<|im_start|>assistant\n" + self.prefix, special=True), 0, {}
        for i, k in enumerate(keys):
            n += self._eval(("{" if i == 0 else ",\n ") + f'"{k}":')
            got = ""
            for _ in range(limit):
                tok = int(self.llm.sample(temp=0.0))
                out += 1
                if tok == self.llm.token_eos():
                    break
                got += self.llm.detokenize([tok], special=False).decode(errors="ignore")
                v = got.strip()
                if v.startswith('"') and '"' in v[1:]:
                    v = v[:v.index('"', 1) + 1]
                    break
                if not v.startswith('"') and (v.startswith("null") or "," in v or "}" in v or "\n" in v):
                    v = v.split("}")[0].split("\n")[0].rstrip(",")
                    break
                self.llm.eval([tok])
            v = got.strip()
            v = v[1:].split('"')[0] if v.startswith('"') else None if v.startswith("null") else re.split(r"[}\n]|,(?!\d)", v)[0]
            self._eval(" " + json.dumps(v, ensure_ascii=False))
            vals[k] = v
        return {"values": vals, "in": n, "out": out, "seconds": round(time.time() - t, 1)}

    def write(self, question, max_tokens=900):
        self.llm.load_state(self.state)
        t = time.time()
        n, ids = self._eval(question + "<|im_end|>\n<|im_start|>assistant\n" + self.prefix, special=True), []
        for _ in range(max_tokens):
            tok = int(self.llm.sample(temp=0.0))
            if tok == self.llm.token_eos() or tok in self.stops:
                break
            ids.append(tok)
            self.llm.eval([tok])
        return {"text": self.llm.detokenize(ids).decode(errors="ignore"), "in": n, "out": len(ids), "seconds": round(time.time() - t, 1)}


class API:
    """Any OpenAI-compatible API. Set EATENYET_KEY; the address defaults to OpenRouter, which has free models."""

    def __init__(self, name):
        self.name, self.date = name, os.environ.get("EATENYET_DATE", "")

    def _call(self, prompt, schema=None, max_tokens=8000):
        body = {"model": self.name, "max_tokens": max_tokens, "messages": [{"role": "user", "content": prompt}]}
        if schema:
            body["response_format"] = {"type": "json_schema", "json_schema": {"name": "terms", "schema": schema}}
        req = urllib.request.Request(os.environ.get("EATENYET_URL", "https://openrouter.ai/api/v1/chat/completions"), data=json.dumps(body).encode(),
                                     headers={"Authorization": "Bearer " + os.environ["EATENYET_KEY"], "Content-Type": "application/json"})
        t = time.time()
        with urllib.request.urlopen(req, timeout=300) as r:
            d = json.load(r)
        return {"text": d["choices"][0]["message"]["content"], "in": d["usage"]["prompt_tokens"], "out": d["usage"]["completion_tokens"], "seconds": round(time.time() - t, 1)}

    def open(self, document):
        self.document = document
        return {"in": 0, "seconds": 0}

    def fill(self, question, keys, limit=None):
        sch = {"type": "object", "properties": {k: {"type": ["string", "null"]} for k in keys}, "required": list(keys), "additionalProperties": False}
        r = self._call(self.document + question, sch)
        m = re.search(r"\{.*\}", r.pop("text") or "", re.S)         # some models wrap the JSON in words
        try:
            d = json.loads(m.group(0))
        except (AttributeError, json.JSONDecodeError):
            d = {}
        return {"values": {k: d.get(k) for k in keys}, **r}

    def write(self, question, max_tokens=8000):
        return self._call(self.document + question, None, max_tokens)


def load(name):
    return Local(name) if name in LOCAL else API(name)
