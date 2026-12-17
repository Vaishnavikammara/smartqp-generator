"""Live Gemini path, exercised with a fake client: valid JSON is used, malformed JSON falls back."""
from fastapi.testclient import TestClient

from app.main import app
from app.services.llm import parse_json_reply, LLM
from tests.helpers import faculty_token
from tests.test_question_engine import _engine


class FakeLLM:
    def __init__(self, reply):
        self.reply = reply

    def available(self):
        return True

    def complete_json(self, system, user, purpose=""):
        assert "examiner" in system and "JSON" in system
        import json as _json
        topic = _json.loads(user).get("topic", "")
        # a real LLM writes about the topic it is asked about
        return parse_json_reply(self.reply.replace("L1 and L2 regularisation", f"{topic} and its alternatives"))


VALID = '''```json
[{"question": "Compare L1 and L2 regularisation in terms of their effect on the learned weights, with one use of each.",
  "type": "comparison", "marks": 5, "bloom_level": "L4", "diagram_required": false,
  "expected_answer_points": ["L1 sparsity", "L2 shrinkage"]}]
```'''


def test_valid_llm_json_is_used():
    """Bloom follows the CO: on an L4 (Analyse) CO the LLM's L4 comparison is accepted."""
    eng, mods, _ = _engine()
    eng.llm = FakeLLM(VALID)
    mods[1].co_mapping = "CO5"
    q = eng.generate_one(mods[1], 5, "descriptive", "Medium", "Analyse", "CO5", "Set A", slot_key="v", pool=[])
    assert eng.co_levels.get("CO5") == "L4"
    assert q["generation_source"] == "llm"
    assert q["bloom_code"] == "L4" and q["answer_points"] == ["L1 sparsity", "L2 shrinkage"]
    assert q["co_level"] == "CO5" and q["keywords"]


ANALYSE_ONLY = '''[{"question": "Analyze why L1 regularisation drives some weights to exactly zero while L2 only shrinks them.",
  "type": "analysis", "marks": 5, "bloom_level": "L4", "diagram_required": false, "expected_answer_points": ["geometry of penalties"]}]'''


def test_llm_question_above_co_level_is_rejected():
    """On an L2 (Understand) CO, an L4-only question ('Analyze', listed only under Analyzing) is not accepted."""
    eng, mods, _ = _engine()
    eng.llm = FakeLLM(ANALYSE_ONLY)
    mods[1].co_mapping = "CO2"
    q = eng.generate_one(mods[1], 5, "descriptive", "Medium", None, None, "Set A", slot_key="w", pool=[])
    assert eng.co_levels.get("CO2") == "L2"
    assert q["generation_source"] != "llm" and int(q["bloom_code"][1]) <= 2


def test_malformed_llm_json_falls_back():
    eng, mods, _ = _engine()
    eng.llm = FakeLLM("Sure! Here are some great questions: 1) Explain stuff")
    q = eng.generate_one(mods[1], 5, "descriptive", "Medium", "Understand", None, "Set A", slot_key="m", pool=[])
    assert q["generation_source"] in ("library", "numerical", "template") and q["question_text"]


def test_wrapper_mock_mode_never_calls_network(monkeypatch):
    monkeypatch.setenv("SMARTQP_LLM_MODE", "mock")
    assert LLM().complete_json("s", "u") is None and not LLM().available()


def test_api_key_dialog_endpoint_saves_key(monkeypatch):
    """The existing API key dialog posts gemini_api_key; the key is stored for the process. No network call here."""
    import os
    from app.services import gemini_client
    monkeypatch.setenv("GEMINI_API_KEY", "")  # restored after the test
    monkeypatch.setattr(gemini_client.GeminiClient, "verify_connection",
                        lambda self: {"status": "success", "model": self.model_name, "message": "stubbed"})
    c = TestClient(app)
    token, _ = faculty_token(c)
    h = {"Authorization": f"Bearer {token}"}
    r = c.post("/api/auth/api-key", headers=h, json={"gemini_api_key": "test-key-not-real-123"})
    assert r.status_code == 200, r.text
    assert os.environ["GEMINI_API_KEY"] == "test-key-not-real-123"
    assert c.get("/api/auth/api-key/status", headers=h).status_code == 200
