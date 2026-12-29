"""Opt-in hosted exam inference. Fixed destinations; never retain the remote body."""

from http.client import HTTPException
import json
import os
import re
from urllib.error import HTTPError
from urllib.request import build_opener, HTTPRedirectHandler, Request

from .exam_deliberate import SUFFIX, structured

ENV = {"openai": "OPENAI_API_KEY", "gemini": "GEMINI_API_KEY"}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def messages(text):
    start = "<|im_start|>system\n"
    end = "<|im_end|>\n<|im_start|>assistant\n" + SUFFIX
    if not text.startswith(start) or not text.endswith(end):
        raise ValueError("invalid exam chat template")
    system, user = text[len(start) : -len(end)].split("<|im_end|>\n<|im_start|>user\n")
    return system, user


def result(status, answer="", n=None, m=None):
    if not all(type(v) is int and v >= 0 for v in (n, m)):
        n = m = None
    choice = None
    if status == "ok":
        label = answer.strip().upper() if isinstance(answer, str) else ""
        if re.fullmatch("[ABCD]", label):
            choice = "ABCD".index(label) + 1
        else:
            status = "invalid_label"
    return dict(status=status, choice=choice, input_tokens=n, output_tokens=m)


def parse(provider, data):
    if provider == "openai":
        usage = data.get("usage") or {}
        n, m = usage.get("input_tokens"), usage.get("output_tokens")
        if data.get("status") != "completed":
            return result("incomplete", "", n, m)
        parts = [p for item in data["output"] if item["type"] == "message" for p in item["content"]]
        text = parts[0]["text"] if len(parts) == 1 and parts[0]["type"] == "output_text" else ""
    else:
        usage = data.get("usageMetadata") or {}
        n = usage.get("promptTokenCount")
        total = usage.get("totalTokenCount")
        m = total - n if type(total) is int and type(n) is int else None
        choices = data.get("candidates") or []
        if len(choices) != 1 or choices[0].get("finishReason") != "STOP":
            return result("incomplete", "", n, m)
        parts = [p for p in choices[0]["content"]["parts"] if not p.get("thought")]
        text = parts[0].get("text") if len(parts) == 1 else ""
    return result("ok", text, n, m)


class Hosted:
    def __init__(self, provider, model, *, enabled=False, steps=False, max_output=512, timeout=90):
        if not enabled:
            raise ValueError("hosted inference requires --allow-remote")
        if provider not in ENV or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,149}", model):
            raise ValueError("invalid provider or model")
        if not 16 <= max_output <= 16384 or not 0 < timeout <= 600:
            raise ValueError("invalid output or timeout limit")
        key = ENV[provider]
        self._secret = os.getenv(key, "").strip()
        if not self._secret:
            raise ValueError(f"set {key} in the process environment")
        self.config = dict(
            provider=provider, model=model, steps=steps, max_output=max_output, timeout=timeout
        )
        self._open = build_opener(NoRedirect()).open
        self.blocked = False

    def request(self, text):
        c = self.config
        system, user = messages(structured(text) if c["steps"] else text)
        headers = {"Content-Type": "application/json"}
        if c["provider"] == "openai":
            url = "https://api.openai.com/v1/responses"
            headers["Authorization"] = "Bearer " + self._secret
            body = dict(
                model=c["model"],
                instructions=system,
                input=user,
                store=False,
                max_output_tokens=c["max_output"],
            )
        else:
            url = (
                "https://generativelanguage.googleapis.com/v1beta/models/"
                + c["model"]
                + ":generateContent"
            )
            headers["x-goog-api-key"] = self._secret
            body = dict(
                systemInstruction=dict(parts=[dict(text=system)]),
                contents=[dict(role="user", parts=[dict(text=user)])],
                generationConfig=dict(temperature=0, maxOutputTokens=c["max_output"]),
            )
        return Request(
            url, data=json.dumps(body, ensure_ascii=False).encode(), headers=headers, method="POST"
        )

    def answer(self, text):
        if self.blocked:
            return result("blocked")
        req = self.request(text)
        try:
            with self._open(req, timeout=self.config["timeout"]) as response:
                raw = response.read(1048577)
                if len(raw) > 1048576:
                    return result("oversize")
                return parse(self.config["provider"], json.loads(raw))
        except HTTPError as exc:
            self.blocked = exc.code in (400, 401, 403, 404, 429)
            exc.close()
            return result(f"http_{exc.code}")
        except (HTTPException, OSError):
            return result("transport")
        except (ValueError, TypeError, KeyError, AttributeError, IndexError, RecursionError):
            return result("invalid_response")
