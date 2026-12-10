"""The local model client, with llama-cpp replaced by a fake."""
import json

import pytest

from src.llm import client
from src.llm.download import files_to_fetch


class FakeLlama:
    def __init__(self, text):
        self.text = text
        self.calls = []

    def create_chat_completion(self, **kwargs):
        self.calls.append(kwargs)
        return {"choices": [{"message": {"content": self.text}}]}


def use(monkeypatch, text):
    fake = FakeLlama(text)
    monkeypatch.setattr(client, "_model", fake)
    return fake


def test_decoding_is_greedy_with_a_fixed_seed(monkeypatch):
    fake = use(monkeypatch, "Hello!")

    assert client.chat_text("sys", "user") == "Hello!"

    call = fake.calls[0]
    assert call["temperature"] == 0 and call["seed"] == client.SEED
    assert call["messages"][0] == {"role": "system", "content": "sys"}


def test_chat_json_passes_the_schema_and_parses(monkeypatch):
    fake = use(monkeypatch, json.dumps({"intent": "VIEW_STANDINGS"}))
    schema = {"type": "object"}

    assert client.chat_json("s", "u", schema) == {"intent": "VIEW_STANDINGS"}
    assert fake.calls[0]["response_format"] == {"type": "json_object",
                                                "schema": schema}


@pytest.mark.parametrize("text", ["not json", "[1, 2]"])
def test_chat_json_rejects_unusable_output(monkeypatch, text):
    use(monkeypatch, text)

    with pytest.raises(client.LLMUnavailable):
        client.chat_json("s", "u", {})


def test_missing_model_file_setting_is_unavailable():
    assert client.model_file() is None
    assert client.is_available() is False

    with pytest.raises(client.LLMUnavailable, match="MODEL_FILE"):
        client.chat_text("s", "u")


def test_placeholder_model_file_counts_as_unset(monkeypatch):
    monkeypatch.setenv("MODEL_FILE", "[file name]")

    assert client.model_file() is None


def test_missing_weights_point_to_the_download(monkeypatch, tmp_path):
    monkeypatch.setattr(client, "MODELS_DIR", tmp_path)
    monkeypatch.setenv("MODEL_FILE", "model.gguf")

    with pytest.raises(client.LLMUnavailable, match="download"):
        client.chat_text("s", "u")


def test_failed_load_is_remembered_not_retried(monkeypatch, tmp_path):
    monkeypatch.setattr(client, "MODELS_DIR", tmp_path)
    monkeypatch.setenv("MODEL_FILE", "model.gguf")

    with pytest.raises(client.LLMUnavailable):
        client.chat_text("s", "u")

    (tmp_path / "model.gguf").write_text("now it exists")

    with pytest.raises(client.LLMUnavailable, match="download"):
        client.chat_text("s", "u")  # same remembered reason, no second load


def test_sharded_models_download_every_part():
    assert files_to_fetch("m-q4_k_m.gguf") == ["m-q4_k_m.gguf"]
    assert files_to_fetch("m-q4_k_m-00001-of-00002.gguf") == [
        "m-q4_k_m-00001-of-00002.gguf", "m-q4_k_m-00002-of-00002.gguf"]
