"""
Local LLM client.

Loads the quantised GGUF model (Qwen2.5-7B-Instruct, Q4_K_M) once with
llama-cpp-python and exposes two calls: chat_json() for schema-constrained
JSON and chat_text() for a short plain-text reply.

Decoding is greedy (temperature 0) with a fixed seed, so the same prompt
gives the same output on the same machine and build. The first call is
slower because the model loads then. If the model cannot be loaded, every
call raises LLMUnavailable and the callers fall back to the rules and the
template replies.
"""

import json
import os
import threading
from importlib.util import find_spec
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ENV_FILE = ROOT / ".env"

try:
    from dotenv import load_dotenv
    load_dotenv(ENV_FILE)
    DOTENV_INSTALLED = True
except ImportError:  # python-dotenv is optional; plain environment still works
    DOTENV_INSTALLED = False

MODELS_DIR = Path(os.getenv("MODELS_DIR", ROOT / "models"))

SEED = 42
DEFAULT_REPO = "Qwen/Qwen2.5-7B-Instruct-GGUF"
DEFAULT_N_CTX = 4096


class LLMUnavailable(Exception):
    """The local model cannot be used; the caller falls back."""


_model = None
_load_error: str | None = None
_lock = threading.Lock()  # llama.cpp contexts are not thread safe


def model_repo() -> str:
    return os.getenv("MODEL_REPO", DEFAULT_REPO)


def model_file() -> str | None:
    value = os.getenv("MODEL_FILE", "").strip()
    return value if value and not value.startswith("[") else None


def env_diagnosis() -> str:
    """Why MODEL_FILE is not set, for error messages."""

    if not DOTENV_INSTALLED:
        return ("python-dotenv is not installed in this Python, so .env is "
                "not read (pip install python-dotenv, or run inside the venv)")

    if not ENV_FILE.exists():
        return f"{ENV_FILE} does not exist (cp .env.example .env)"

    raw = os.getenv("MODEL_FILE")

    if raw is None:
        return f"{ENV_FILE} has no MODEL_FILE line"

    if not raw.strip():
        return ("MODEL_FILE is empty; a MODEL_FILE= line in your shell "
                "environment overrides .env, or the .env value is blank")

    return f"MODEL_FILE={raw!r} looks like a placeholder"


def model_path() -> Path | None:
    name = model_file()
    return MODELS_DIR / name if name else None


def _int_env(name: str, default: int | None) -> int | None:
    try:
        return int(os.getenv(name, ""))
    except ValueError:
        return default


def is_available() -> bool:
    """True when the weights are on disk and llama-cpp-python is installed."""
    path = model_path()
    return (path is not None and path.exists()
            and find_spec("llama_cpp") is not None)


def _load():
    """Load the model once. A failed load is remembered, not retried."""

    global _model, _load_error

    if _model is not None:
        return _model

    if _load_error is not None:
        raise LLMUnavailable(_load_error)

    path = model_path()

    try:
        if path is None:
            raise LLMUnavailable(f"MODEL_FILE is not set: {env_diagnosis()}")

        if not path.exists():
            raise LLMUnavailable(
                f"{path} not found; run python -m src.llm.download"
            )

        try:
            from llama_cpp import Llama
        except ImportError as error:
            raise LLMUnavailable(f"llama-cpp-python is not installed: {error}")

        _model = Llama(
            model_path=str(path),
            n_ctx=_int_env("N_CTX", DEFAULT_N_CTX),
            n_threads=_int_env("N_THREADS", None),
            n_gpu_layers=_int_env("N_GPU_LAYERS", 0),
            seed=SEED,
            verbose=False,
        )

    except LLMUnavailable as error:
        _load_error = str(error)
        raise

    except Exception as error:  # corrupt file, out of memory, ...
        _load_error = f"could not load the model: {error}"
        raise LLMUnavailable(_load_error)

    return _model


def _chat(system: str, user: str, max_tokens: int, **options) -> str:
    model = _load()

    with _lock:
        response = model.create_chat_completion(
            messages=[{"role": "system", "content": system},
                      {"role": "user", "content": user}],
            temperature=0,
            seed=SEED,
            max_tokens=max_tokens,
            **options,
        )

    return (response["choices"][0]["message"]["content"] or "").strip()


def chat_json(system: str, user: str, schema: dict,
              max_tokens: int = 256) -> dict:
    """Generate JSON constrained to the schema, so the output always parses."""

    text = _chat(system, user, max_tokens,
                 response_format={"type": "json_object", "schema": schema})

    try:
        data = json.loads(text)
    except json.JSONDecodeError as error:
        raise LLMUnavailable(f"the model returned invalid JSON: {error}")

    if not isinstance(data, dict):
        raise LLMUnavailable("the model returned JSON that is not an object")

    return data


def chat_text(system: str, user: str, max_tokens: int = 300) -> str:
    """Generate a short plain-text reply."""

    return _chat(system, user, max_tokens)
