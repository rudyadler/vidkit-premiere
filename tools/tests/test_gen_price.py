import json
import time

from vidkit import gen

EP = "fal-ai/nano-banana-pro/edit"
PRICE = {"endpoint_id": EP, "unit_price": 0.15, "unit": "images", "currency": "USD"}


class Reply:
    def __init__(self, body):
        self.body = body

    def json(self):
        return self.body


def fal(monkeypatch, body):
    calls = []
    monkeypatch.setattr(gen, "key", lambda name: "k")
    monkeypatch.setattr(gen.httpx, "get", lambda *a, **kw: calls.append(1) or Reply(body))
    return calls


def test_a_failed_price_lookup_is_retried_not_trusted_for_a_day(tmp_path, monkeypatch):
    monkeypatch.setattr(gen, "CACHE", tmp_path)
    # what the 09:44 failure left behind: an entry with no price, an hour old
    (tmp_path / "fal-prices.json").write_text(json.dumps({EP: {"at": time.time() - 3600}}))
    calls = fal(monkeypatch, {"prices": [PRICE]})
    assert gen.estimate(EP, {}, [tmp_path / "k1.png", tmp_path / "k1_1.png"]) == 0.3
    assert len(calls) == 1
    gen.price(EP)  # a real price is kept for the day
    assert len(calls) == 1


def test_an_empty_answer_is_asked_again_after_ten_minutes(tmp_path, monkeypatch):
    monkeypatch.setattr(gen, "CACHE", tmp_path)
    calls = fal(monkeypatch, {"prices": []})
    assert gen.price(EP).get("unit_price") is None
    gen.price(EP)
    assert len(calls) == 1  # not hammered within the window
    cache = json.loads((tmp_path / "fal-prices.json").read_text())
    cache[EP]["at"] -= 601
    (tmp_path / "fal-prices.json").write_text(json.dumps(cache))
    gen.price(EP)
    assert len(calls) == 2
