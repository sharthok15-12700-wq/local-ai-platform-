'''
# app/models/llm_loader.py

from llama_cpp import Llama
from pathlib import Path
from app.config import settings

class LLMEngine:
    def __init__(self):
        model_dir = Path(settings.model_path)

        # Pick the first .gguf model in the models directory
        models = list(model_dir.glob("*.gguf"))
        if not models:
            raise FileNotFoundError(
                f"No GGUF model found in {model_dir}. "
                "Please download a GGUF model and place it there."
            )

        self.model_path = str(models[0])

        self.llm = Llama(
            model_path=self.model_path,
            n_ctx=4096,
            n_threads=8,        # adjust based on CPU cores
            verbose=False
        )

    def generate(self, prompt: str, max_tokens: int = 256):
        response = self.llm(
            prompt,
            max_tokens=max_tokens,
            stop=["</s>"],
            echo=False
        )

        return response["choices"][0]["text"].strip()


'''

'''
#app/models/llm_loader.py

from llama_cpp import Llama
from pathlib import Path
from app.config import settings


class LLMEngine:
    def __init__(self, model_key: str = "smart"):
        model_dir = Path(settings.model_path)

        # Map logical names to filename patterns
        model_map = {
            "fast": ["phi-3", "phi3", "phi"],
            "smart": ["mistral"]
        }

        patterns = model_map.get(model_key, ["mistral"])

        models = list(model_dir.glob("*.gguf"))
        if not models:
            raise FileNotFoundError(
                f"No GGUF model found in {model_dir}. "
                "Please download GGUF models and place them there."
            )

        chosen = None
        for m in models:
            lower = m.name.lower()
            if any(p in lower for p in patterns):
                chosen = m
                break

        if chosen is None:
            available = [m.name for m in models]
            raise FileNotFoundError(
                f"No model found for key '{model_key}' in {model_dir}. "
                f"Available GGUF files: {available}"
            )

        self.model_key = model_key
        self.model_path = str(chosen)

        self.llm = Llama(
            model_path=self.model_path,
            n_ctx=4096,
            n_threads=8,
            verbose=False
        )

    def generate(self, prompt: str, max_tokens: int = 256):
        response = self.llm(
            prompt,
            max_tokens=max_tokens,
            stop=["</s>"],
            echo=False
        )
        return response["choices"][0]["text"].strip()


class LLMRouter:
    def __init__(self):
        self._models = {}

    def get_model(self, model_key: str) -> LLMEngine:
        if model_key not in self._models:
            self._models[model_key] = LLMEngine(model_key=model_key)
        return self._models[model_key]

    def generate(self, prompt: str, model_key: str = "smart", max_tokens: int = 256) -> str:
        model = self.get_model(model_key)
        return model.generate(prompt, max_tokens=max_tokens)

'''
# app/models/llm_loader.py

'''


import os
from pathlib import Path
from llama_cpp import Llama
from app.config import settings


class LLMEngine:
    def __init__(self, model_key: str = "fast"):
        model_dir = Path(settings.model_path)

        # Per-model runtime config
        model_map = {
            "fast": {
                "patterns": ["phi-3", "phi3", "phi", "qwen2.5-3b", "qwen"],
                "n_ctx": 1536,
                "default_max_tokens": 120,
            },
            "smart": {
                "patterns": ["mistral"],
                "n_ctx": 2048,
                "default_max_tokens": 180,
            },
        }

        cfg = model_map.get(model_key, model_map["fast"])
        patterns = cfg["patterns"]

        models = list(model_dir.glob("*.gguf"))
        if not models:
            raise FileNotFoundError(
                f"No GGUF model found in {model_dir}. "
                "Please download GGUF models and place them there."
            )

        chosen = None
        for m in models:
            lower = m.name.lower()
            if any(p in lower for p in patterns):
                chosen = m
                break

        if chosen is None:
            available = [m.name for m in models]
            raise FileNotFoundError(
                f"No model found for key '{model_key}' in {model_dir}. "
                f"Available GGUF files: {available}"
            )

        self.model_key = model_key
        self.model_path = str(chosen)
        self.default_max_tokens = cfg["default_max_tokens"]

        # CPU tuning
        cpu_count = os.cpu_count() or 8
        threads = max(1, cpu_count - 1)

        # Optional GPU offload
        # Add this to config later if you want:
        # LLM_N_GPU_LAYERS=0
        gpu_layers = 0
        if hasattr(settings, "llm_n_gpu_layers"):
            try:
                gpu_layers = int(settings.llm_n_gpu_layers)
            except Exception:
                gpu_layers = 0

        self.llm = Llama(
            model_path=self.model_path,
            n_ctx=cfg["n_ctx"],
            n_threads=threads,
            n_threads_batch=threads,
            n_batch=512,
            n_gpu_layers=gpu_layers,
            verbose=False,
        )

    def generate(self, prompt: str, max_tokens: int | None = None) -> str:
        if max_tokens is None:
            max_tokens = self.default_max_tokens

        response = self.llm(
            prompt,
            max_tokens=max_tokens,
            temperature=0.2,
            top_p=0.9,
            stop=["</s>", "<|end|>"],
            echo=False,
        )
        return response["choices"][0]["text"].strip()


class LLMRouter:
    def __init__(self):
        self._models = {}

    def get_model(self, model_key: str) -> LLMEngine:
        if model_key not in self._models:
            self._models[model_key] = LLMEngine(model_key=model_key)
        return self._models[model_key]

    def generate(
        self,
        prompt: str,
        model_key: str = "fast",
        max_tokens: int | None = None,
    ) -> str:
        model = self.get_model(model_key)
        return model.generate(prompt, max_tokens=max_tokens)


'''

'''


# app/models/llm_loader.py

import os
from pathlib import Path
from llama_cpp import Llama
from app.config import settings


class LLMEngine:
    def __init__(self, model_key: str = "fast"):
        model_dir = Path(settings.model_path)

        model_map = {
            "fast": {
                "patterns": ["phi-3", "phi3", "phi", "qwen2.5-3b", "qwen"],
                "n_ctx": 1536,
                "default_max_tokens": 120,
            },
            "smart": {
                "patterns": ["mistral"],
                "n_ctx": 2048,
                "default_max_tokens": 180,
            },
        }

        cfg = model_map.get(model_key, model_map["fast"])
        patterns = cfg["patterns"]

        models = list(model_dir.glob("*.gguf"))
        if not models:
            raise FileNotFoundError(
                f"No GGUF model found in {model_dir}. "
                "Please download GGUF models and place them there."
            )

        chosen = None
        for m in models:
            lower = m.name.lower()
            if any(p in lower for p in patterns):
                chosen = m
                break

        if chosen is None:
            available = [m.name for m in models]
            raise FileNotFoundError(
                f"No model found for key '{model_key}' in {model_dir}. "
                f"Available GGUF files: {available}"
            )

        self.model_key = model_key
        self.model_path = str(chosen)
        self.default_max_tokens = cfg["default_max_tokens"]

        cpu_count = os.cpu_count() or 8
        threads = max(1, cpu_count - 1)

        gpu_layers = 0
        if hasattr(settings, "llm_n_gpu_layers"):
            try:
                gpu_layers = int(settings.llm_n_gpu_layers)
            except Exception:
                gpu_layers = 0

        self.llm = Llama(
            model_path=self.model_path,
            n_ctx=cfg["n_ctx"],
            n_threads=threads,
            n_threads_batch=threads,
            n_batch=512,
            n_gpu_layers=gpu_layers,
            verbose=False,
        )


    
    def generate(self, prompt: str, max_tokens: int | None = None) -> str:
        if max_tokens is None:
            max_tokens = self.default_max_tokens

        response = self.llm(
            prompt,
            max_tokens=max_tokens,
            temperature=0.1,
            top_p=0.9,
            stop=[
                "</s>",
                "<|end|>",
                "<|assistant|>",
                "<|user|>",
                "<|system|>",
                "\nQuestion:",
                "\n\nQuestion:",
                "\nUser question:",
                "\n\nUser question:",
                "\nAnswer:",
                "\n\nAnswer:",
                "\nFinal answer:",
                "\n\nFinal answer:",
                "\n---",
            ],
            echo=False,
        )

        text = response["choices"][0]["text"].strip()

        # Remove known leaked template tokens
        text = (
            text.replace("<|assistant|>", "")
            .replace("<|user|>", "")
            .replace("<|system|>", "")
            .strip()
        )

        # Cut off clear continuation markers
        cut_markers = [
            "\nQuestion:",
            "\n\nQuestion:",
            "\nUser question:",
            "\n\nUser question:",
            "\nAnswer:",
            "\n\nAnswer:",
            "\nFinal answer:",
            "\n\nFinal answer:",
            "\n---",
            "\nSupport=",
            "\n\nSupport=",
        ]
        for marker in cut_markers:
            if marker in text:
                text = text.split(marker)[0].strip()

        # Split into non-empty paragraphs
        parts = [p.strip() for p in text.split("\n\n") if p.strip()]

        # If there is at least one meaningful answer paragraph,
        # drop trailing "I don't know." style fragments
        meaningful_parts = []
        for p in parts:
            low = p.lower().strip()

            # discard pure fallback-only blocks if we already have a better answer
            if low in {
                "i don't know.",
                "i don't know",
                "support= i don't know.",
                "support= i don't know",
            }:
                continue

            # discard fallback-intro blocks
            if low.startswith("support="):
                continue

            meaningful_parts.append(p)

        if meaningful_parts:
            # Keep the first strong answer block only for cleaner UX
            answer = meaningful_parts[0].strip()

            # If the first kept paragraph still contains trailing fallback text, trim it
            bad_tails = [
                "\nI don't know.",
                "\nI don't know",
                "\n\nI don't know.",
                "\n\nI don't know",
                "Support= I don't know.",
                "Support= I don't know",
            ]
            for tail in bad_tails:
                if tail in answer:
                    answer = answer.split(tail)[0].strip()

            return answer

        # Final fallback if nothing usable remains
        text = text.strip()

        if "I don't know" in text and len(text) > len("I don't know.") + 20:
            # Keep content before the fallback if available
            idx = text.find("I don't know")
            prefix = text[:idx].strip()
            if prefix:
                return prefix

        return text or "I don't know."







class LLMRouter:
    def __init__(self):
        self._models = {}

    def get_model(self, model_key: str) -> LLMEngine:
        if model_key not in self._models:
            self._models[model_key] = LLMEngine(model_key=model_key)
        return self._models[model_key]

    def generate(
        self,
        prompt: str,
        model_key: str = "fast",
        max_tokens: int | None = None,
    ) -> str:
        model = self.get_model(model_key)
        return model.generate(prompt, max_tokens=max_tokens)



'''

'''
# app/models/llm_loader.py

import os
from pathlib import Path
from llama_cpp import Llama
from app.config import settings


class LLMEngine:
    def __init__(self, model_key: str = "fast"):
        model_dir = Path(settings.model_path)

        model_map = {
            "fast": {
                "patterns": ["phi-3", "phi3", "phi", "qwen2.5-3b", "qwen"],
                "n_ctx": 1536,
                "default_max_tokens": 160,
            },
            "smart": {
                "patterns": ["mistral"],
                "n_ctx": 2048,
                "default_max_tokens": 240,
            },
        }

        cfg = model_map.get(model_key, model_map["fast"])
        patterns = cfg["patterns"]

        models = list(model_dir.glob("*.gguf"))
        if not models:
            raise FileNotFoundError(
                f"No GGUF model found in {model_dir}. "
                "Please download GGUF models and place them there."
            )

        chosen = None
        for m in models:
            lower = m.name.lower()
            if any(p in lower for p in patterns):
                chosen = m
                break

        if chosen is None:
            available = [m.name for m in models]
            raise FileNotFoundError(
                f"No model found for key '{model_key}' in {model_dir}. "
                f"Available GGUF files: {available}"
            )

        self.model_key = model_key
        self.model_path = str(chosen)
        self.default_max_tokens = cfg["default_max_tokens"]

        cpu_count = os.cpu_count() or 8
        threads = max(1, cpu_count - 1)

        gpu_layers = 0
        if hasattr(settings, "llm_n_gpu_layers"):
            try:
                gpu_layers = int(settings.llm_n_gpu_layers)
            except Exception:
                gpu_layers = 0

        self.llm = Llama(
            model_path=self.model_path,
            n_ctx=cfg["n_ctx"],
            n_threads=threads,
            n_threads_batch=threads,
            n_batch=384,
            n_gpu_layers=gpu_layers,
            verbose=False,
        )

    def generate(self, prompt: str, max_tokens: int | None = None) -> str:
        if max_tokens is None:
            max_tokens = self.default_max_tokens

        response = self.llm(
            prompt,
            max_tokens=max_tokens,
            temperature=0.05,
            top_p=0.9,
            repeat_penalty=1.10,
            stop=[
                "</s>",
                "<|end|>",
                "<|assistant|>",
                "<|user|>",
                "<|system|>",
                "\nQuestion:",
                "\nUser question:",
                "\nAnswer:",
                "\nResponse:",
                "\nContext:",
                "\nSupport=",
                "\n===",
                "===",
            ],
            echo=False,
        )

        text = response["choices"][0]["text"].strip()

        text = (
            text.replace("<|assistant|>", "")
            .replace("<|user|>", "")
            .replace("<|system|>", "")
            .strip()
        )

        for marker in [
            "\nQuestion:",
            "\nUser question:",
            "\nAnswer:",
            "\nResponse:",
            "\nContext:",
            "\nSupport=",
            "\n===",
            "===",
        ]:
            if marker in text:
                text = text.split(marker)[0].strip()

        return text.strip()


class LLMRouter:
    def __init__(self):
        self._models = {}

    def get_model(self, model_key: str) -> LLMEngine:
        if model_key not in self._models:
            self._models[model_key] = LLMEngine(model_key=model_key)
        return self._models[model_key]

    def generate(
        self,
        prompt: str,
        model_key: str = "fast",
        max_tokens: int | None = None,
    ) -> str:
        model = self.get_model(model_key)
        return model.generate(prompt, max_tokens=max_tokens)
'''


#Demo Only 
import os
from pathlib import Path
from llama_cpp import Llama
from app.config import settings


class LLMEngine:
    def __init__(self, model_key: str = "fast"):
        model_dir = Path(settings.model_path)

        model_map = {
            "fast": {
                "patterns": ["phi-3", "phi3", "phi", "qwen2.5-3b", "qwen"],
                "n_ctx": 2048,
                "default_max_tokens": 160,
            },
            "smart": {
                "patterns": ["mistral"],
                "n_ctx": 1792,
                "default_max_tokens": 180,
            },
        }

        cfg = model_map.get(model_key, model_map["fast"])
        patterns = cfg["patterns"]

        models = list(model_dir.glob("*.gguf"))
        if not models:
            raise FileNotFoundError(
                f"No GGUF model found in {model_dir}. "
                "Please download GGUF models and place them there."
            )

        chosen = None
        for m in models:
            lower = m.name.lower()
            if any(p in lower for p in patterns):
                chosen = m
                break

        if chosen is None:
            available = [m.name for m in models]
            raise FileNotFoundError(
                f"No model found for key '{model_key}' in {model_dir}. "
                f"Available GGUF files: {available}"
            )

        self.model_key = model_key
        self.model_path = str(chosen)
        self.default_max_tokens = cfg["default_max_tokens"]

        cpu_count = os.cpu_count() or 8
        threads = max(1, cpu_count - 1)

        gpu_layers = 0
        if hasattr(settings, "llm_n_gpu_layers"):
            try:
                gpu_layers = int(settings.llm_n_gpu_layers)
            except Exception:
                gpu_layers = 0

        self.llm = Llama(
            model_path=self.model_path,
            n_ctx=cfg["n_ctx"],
            n_threads=threads,
            n_threads_batch=threads,
            n_batch=320,
            n_gpu_layers=gpu_layers,
            verbose=False,
        )

    def generate(self, prompt: str, max_tokens: int | None = None) -> str:
        if max_tokens is None:
            max_tokens = self.default_max_tokens

        response = self.llm(
            prompt,
            max_tokens=max_tokens,
            temperature=0.05,
            top_p=0.9,
            repeat_penalty=1.10,
            stop=[
                "</s>",
                "<|end|>",
                "<|assistant|>",
                "<|user|>",
                "<|system|>",
                "\nQuestion:",
                "\nUser question:",
                "\nAnswer:",
                "\nResponse:",
                "\nContext:",
                "\nSupport=",
                "\n===",
                "===",
            ],
            echo=False,
        )

        text = response["choices"][0]["text"].strip()
        text = (
            text.replace("<|assistant|>", "")
            .replace("<|user|>", "")
            .replace("<|system|>", "")
            .strip()
        )

        for marker in [
            "\nQuestion:",
            "\nUser question:",
            "\nAnswer:",
            "\nResponse:",
            "\nContext:",
            "\nSupport=",
            "\n===",
            "===",
        ]:
            if marker in text:
                text = text.split(marker)[0].strip()

        return text.strip()


class LLMRouter:
    def __init__(self):
        self._models = {}

    def get_model(self, model_key: str) -> LLMEngine:
        if model_key not in self._models:
            self._models[model_key] = LLMEngine(model_key=model_key)
        return self._models[model_key]

    def generate(
        self,
        prompt: str,
        model_key: str = "fast",
        max_tokens: int | None = None,
    ) -> str:
        model = self.get_model(model_key)
        return model.generate(prompt, max_tokens=max_tokens)