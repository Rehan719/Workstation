"""G167 - A TINY MADE-UP ACOUSTIC MODEL FOR THE GUARD (integration_tests/test_g167_open_sources.py): the shape of a
published phoneme model, with made-up numbers that recognise only the tone each class has in fixtures.py. It has heard no
voice, holds no recording and says nothing about how any real model does. Written to the caller's temporary folder only."""
import hashlib
import json
import struct

import numpy as np

from agentic_core.religious_domain.recitation_scoring import _acoustic_child as child
from agentic_core.religious_domain.recitation_scoring import acoustic_runtime as rt
from agentic_core.religious_domain.recitation_scoring import fixtures
from agentic_core.religious_domain.recitation_scoring.phonemes import CLASSES, Passage, Unit

HIDDEN = 160
#  the signs in the order this stand-in numbers them (built by code point); the first is "nothing new"
VOCAB = {rt.LEVEL: {rt.BLANK: 0, **{chr(cp): i + 1 for i, cp in enumerate(rt.SYMBOLS)}}}
CONFIG = {"model_type": "multi_level_ctc", "hidden_act": "swish", "position_embeddings_type": "relative_key",
          "feature_projection_input_dim": 160, "use_intermediate_ffn_before_adapter": False, "adapter_act": "relu",
          "add_adapter": False, "output_hidden_size": HIDDEN, "hidden_size": HIDDEN, "num_hidden_layers": 1,
          "num_attention_heads": 8, "left_max_position_embeddings": 4, "right_max_position_embeddings": 2,
          "num_adapter_layers": 1, "adapter_stride": 2, "adapter_kernel_size": 3, "pad_token_id": 0,
          "layer_norm_eps": 1e-5, "level_to_vocab_size": {rt.LEVEL: len(rt.SYMBOLS) + 1}}


def safetensors(tensors):
    head, at, parts = {}, 0, []
    for k, a in tensors.items():
        raw = np.ascontiguousarray(a, dtype="<f4").tobytes()
        head[k] = {"dtype": "F32", "shape": list(a.shape), "data_offsets": [at, at + len(raw)]}
        at += len(raw)
        parts.append(raw)
    h = json.dumps(head).encode("utf-8")
    return struct.pack("<Q", len(h)) + h + b"".join(parts)


def _heard():
    """(features, the sign each 20 ms is): made-up takes of made-up units, each class in turn; quiet is "nothing new"."""
    first = {}
    for i, c in enumerate(rt.SYMBOLS.values()):
        first.setdefault(c, i + 1)
    xs, ys, rng = [], [], np.random.default_rng(167)
    names = [c for c in CLASSES if c != "sil"]
    for k in range(40):
        order = [names[i] for i in rng.permutation(len(names))]
        units = [Unit(j // 4 + 1, c, "v" if c in "aiu" else "c", float(rng.integers(1, 4))) for j, c in enumerate(order)]
        x = fixtures.take(Passage(units, len(units) // 4 + 1, False), seed=k)
        f = child.features(np, x)
        said = fixtures.StandIn().log_posteriors(x).argmax(1)
        for i in range(len(f)):
            a, b = said[min(2 * i, len(said) - 1)], said[min(2 * i + 1, len(said) - 1)]
            if a == b:
                xs.append(f[i])
                ys.append(first.get(CLASSES[a], 0))
    return np.stack(xs).astype(np.float64), np.array(ys)


def tensors():
    """The whole network's numbers: every layer passes its input through, and one linear layer reads the tones."""
    H, z = HIDDEN, np.zeros
    x, y = _heard()
    norm = lambda v: (v - v.mean(-1, keepdims=True)) / np.sqrt(v.var(-1, keepdims=True) + 1e-5)      # noqa: E731
    x = norm(norm(x))
    n = len(rt.SYMBOLS) + 1
    want = np.where(np.arange(n)[None] == y[:, None], 1.0, 0.0)
    a = np.c_[x, np.ones(len(x))]
    w = np.linalg.solve(a.T @ a + 0.3 * np.eye(H + 1), a.T @ want) * 14.0
    w[H, sorted(set(range(1, n)) - set(y.tolist()))] -= 30.0         # a sign no tone stands for is never written
    p, t = "wav2vec2_bert.encoder.layers.0.", {}
    for k in ("wav2vec2_bert.feature_projection.layer_norm", p + "ffn1_layer_norm", p + "self_attn_layer_norm",
              p + "conv_module.layer_norm", p + "conv_module.depthwise_layer_norm", p + "ffn2_layer_norm", p + "final_layer_norm"):
        t[k + ".weight"], t[k + ".bias"] = np.ones(H), z(H)
    t["wav2vec2_bert.feature_projection.projection.weight"] = np.eye(H)
    t["wav2vec2_bert.feature_projection.projection.bias"] = z(H)
    for f in ("ffn1", "ffn2"):
        t[f"{p}{f}.intermediate_dense.weight"], t[f"{p}{f}.intermediate_dense.bias"] = z((8, H)), z(8)
        t[f"{p}{f}.output_dense.weight"], t[f"{p}{f}.output_dense.bias"] = z((H, 8)), z(H)
    for q in ("q", "k", "v", "out"):
        t[f"{p}self_attn.linear_{q}.weight"], t[f"{p}self_attn.linear_{q}.bias"] = z((H, H)), z(H)
    t[p + "self_attn.distance_embedding.weight"] = z((7, H // 8))
    t[p + "conv_module.pointwise_conv1.weight"], t[p + "conv_module.depthwise_conv.weight"] = z((2 * H, H, 1)), z((H, 1, 3))
    t[p + "conv_module.pointwise_conv2.weight"] = z((H, H, 1))
    t["level_to_lm_head.phonemes.weight"], t["level_to_lm_head.phonemes.bias"] = w[:H].T, w[H]
    return t


def write(folder, weights=None, config=None, vocab=None, fmt="safetensors"):
    """The model's files and the Owner's entry for them, all made up, in `folder`; returns the entry."""
    files = {"model.safetensors": safetensors(tensors()) if weights is None else weights,
             "config.json": json.dumps(config or CONFIG).encode(), "vocab.json": json.dumps(vocab or VOCAB).encode()}
    sha = {k: hashlib.sha256(v).hexdigest() for k, v in files.items()}
    folder.mkdir(parents=True, exist_ok=True)
    for k, v in files.items():
        (folder / k).write_bytes(v)
    listing = "".join(f"{d}  {k}\n" for k, d in sha.items()).encode()
    (folder / "manifest.txt").write_bytes(listing)
    return {"name": "made-up", "licence_page": "https://example.com/made-up", "permits": "made-up", "licence_read_by": "owner",
            "weights": (folder / "model.safetensors").as_posix(), "weights_sha256": sha["model.safetensors"],
            "manifest": (folder / "manifest.txt").as_posix(), "manifest_sha256": hashlib.sha256(listing).hexdigest(),
            "format": fmt}
