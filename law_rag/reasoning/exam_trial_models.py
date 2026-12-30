"""Same 9B revision at higher precision and existing pinned CPU controls."""

from .exam_variants import MODELS as BASE, Variant

MODELS = dict(
    BASE,
    q5=Variant(
        BASE["9b"].MODEL,
        BASE["9b"].REVISION,
        "Qwen3.5-9B-Q5_K_M.gguf",
        "dc2a39aef291f91a9116ad214058da0d86eb648743a124bd8c333787c4b9c91c",
        6577841376,
    ),
)


def included(name, key):
    # Extra prompt diagnostics on the reference model only.
    return name == "9b" or (key[2] in ("plain", "few") and key[3] == 0)
