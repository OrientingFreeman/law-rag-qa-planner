"""Local, stateless generation adapter for tools.transfer_model --command."""

import argparse
import json
import sys
from urllib.request import build_opener, ProxyHandler, HTTPRedirectHandler, Request


class LocalOnly(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def generate(model, payload, send):
    if set(payload) != {"request", "instructions"}:
        raise ValueError("unexpected fields")
    body = dict(
        model=model,
        system=payload["instructions"],
        prompt=json.dumps(payload["request"], ensure_ascii=False),
        stream=False,
        options=dict(temperature=0, seed=0, num_predict=256, num_ctx=8192),
    )
    req = Request(
        "http://127.0.0.1:11434/api/generate",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
    )
    with send(req, timeout=85) as response:
        data = json.loads(response.read(1 << 20))
    if (
        data.get("done") is not True
        or data.get("done_reason") == "length"
        or not isinstance(data.get("response"), str)
    ):
        raise ValueError("incomplete generation")
    return data["response"].strip()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("model", help="already installed local model name")
    a = p.parse_args()
    opener = build_opener(ProxyHandler({}), LocalOnly())
    print(generate(a.model, json.load(sys.stdin), opener.open))
