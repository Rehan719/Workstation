"""G167 (P6.16 clause 2; FU-2163) - THE ACOUSTIC MODEL'S OWN PROCESS. Started only by acoustic_runtime.py as
[python, -s, -B, <this file>, <request.json>] through agentic_core/sandbox/contain.py (an environment built from nothing,
CPU and address-space limits) with the sandbox block and WS_SANDBOX_NET=none. No module imports this file into the
platform's process; it uses numpy and the standard library, never a pickle and never the model publisher's own code.

Before anything else it asserts the block is loaded (exit 3 otherwise). The request holds the weights file's path, its
SHA-256 and the network's settings, never a take. The weights are read ONCE, hashed as they are read, and the tensors are
views of those same bytes: bytes that do not match are refused, and no path is opened a second time after the check. The
take comes as one base64 line on standard input (32-bit samples at 16 kHz), is held in memory only and is never written;
the answer is one JSON line: {ok, frames, symbols, logp (base64, 32-bit)} or {ok: false, refused}.

THE NETWORK is the published speech encoder that model_type multi_level_ctc names, with one CTC head for each level (only
the phonemes head is computed), written out in numpy from the published architecture. The guard holds its output equal, on
made-up weights, to numbers made once with the reference implementation. A layer it does not find is refused.
"""
import base64
import hashlib
import json
import os
import stat
import struct
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
EXIT_NO_BLOCK = 3
HEADER_MOST = 16 * 1024 * 1024
DTYPES = {"F32": "<f4", "F16": "<f2", "F64": "<f8"}


def _block_loaded():
    block = os.environ.get("WS_SANDBOX_BLOCK") or ""
    if not block or (os.environ.get("WS_SANDBOX_NET") or "").strip().lower() != "none":
        return False
    sc = sys.modules.get("sitecustomize")
    if not sc or os.path.dirname(os.path.realpath(getattr(sc, "__file__", "") or "")) != os.path.realpath(block):
        return False
    try:
        os.listdir(ROOT)                         # the live tree is denied: the hook must refuse this
    except PermissionError:
        return True
    except OSError:
        return False
    return False


class Refuse(Exception):
    pass


# ── the weights: safetensors only, from the bytes that were checked ─────────────────────────────────────────────────
def read_checked(path, sha256, most):
    """The file's bytes, hashed as they are read; refused when they are not the ones asked for."""
    h = hashlib.sha256()
    #  review 2: opened without waiting (a pipe put there after the check would never open), and a regular file only
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_NOFOLLOW", 0))
    with os.fdopen(fd, "rb") as f:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise Refuse("the weights are not a file")
        size = st.st_size
        if size > most:
            raise Refuse("the weights file is larger than any this version reads")
        buf, at = bytearray(size), 0
        view = memoryview(buf)
        while at < size:
            n = f.readinto(view[at:at + (1 << 22)])
            if not n:
                break
            h.update(view[at:at + n])
            at += n
        if at != size or f.read(1):
            raise Refuse("the weights file changed while it was read")
    if h.hexdigest() != sha256:
        raise Refuse("the weights are not the bytes whose SHA-256 the Owner's entry holds")
    return buf


def safetensors(np, buf):
    """{name: array} over the buffer itself. The layout: an 8-byte length, a JSON header, then the numbers. Anything
    else (a pickle, a zip, an unknown kind, an offset outside the data) is refused."""
    if len(buf) < 9:
        raise Refuse("the weights are not a safetensors file")
    n = struct.unpack_from("<Q", buf, 0)[0]
    if n > min(HEADER_MOST, len(buf) - 8) or buf[8:9] != b"{":
        raise Refuse("the weights are not a safetensors file")
    try:
        head = json.loads(bytes(buf[8:8 + n]).decode("utf-8"))
    except ValueError:
        raise Refuse("the weights are not a safetensors file") from None
    base, out = 8 + n, {}
    for name, t in head.items():
        if name == "__metadata__":
            continue
        try:
            kind, shape, (a, b) = DTYPES[t["dtype"]], [int(x) for x in t["shape"]], t["data_offsets"]
            count = 1
            for x in shape:
                count *= x
            if min(shape, default=0) < 0 or not 0 <= a <= b <= len(buf) - base or b - a != count * np.dtype(kind).itemsize:
                raise ValueError
        except (KeyError, TypeError, ValueError):
            raise Refuse("the weights hold a tensor this version does not read") from None
        out[name] = np.frombuffer(buf, dtype=kind, count=count, offset=base + a).reshape(shape)
    return out


# ── the sound's features: 80 log-mel bands, 25 ms every 10 ms, two frames stacked ───────────────────────────────────
def features(np, x):
    win, hop, nfft, bands = 400, 160, 512, 80
    n = 1 + (len(x) - win) // hop if len(x) >= win else 0
    n -= n % 2                                   # an odd last frame would be half padding: left out
    if n < 2:
        raise Refuse("the take is too short for the model")
    fr = np.stack([x[i * hop:i * hop + win] for i in range(n)]).astype(np.float64) * 32768.0
    fr -= fr.mean(axis=1, keepdims=True)
    pre = fr.copy()
    pre[:, 1:] -= 0.97 * fr[:, :-1]
    pre[:, 0] *= 1 - 0.97
    window = (0.5 - 0.5 * np.cos(2 * np.pi * np.arange(win) / (win - 1))) ** 0.85
    power = np.abs(np.fft.rfft(pre * window, n=nfft, axis=1)) ** 2
    mel = lambda f: 1127.0 * np.log(1.0 + f / 700.0)                                       # noqa: E731
    edges = np.linspace(mel(20.0), mel(8000.0), bands + 2)
    at = mel(np.arange(nfft // 2) * 16000.0 / nfft)
    up = (at[:, None] - edges[:-2]) / (edges[1:-1] - edges[:-2])
    down = (edges[2:] - at[:, None]) / (edges[2:] - edges[1:-1])
    bank = np.pad(np.maximum(0.0, np.minimum(up, down)), ((0, 1), (0, 0)))
    f = np.log(np.maximum(1.192092955078125e-07, power @ bank)).astype(np.float32)
    f = (f - f.mean(0)) / np.sqrt(f.var(0, ddof=1) + 1e-7)
    return f.reshape(n // 2, bands * 2).astype(np.float32)


# ── the network ─────────────────────────────────────────────────────────────────────────────────────────────────────
class Net:
    def __init__(self, np, tensors, cfg):
        self.np, self.t, self.c = np, tensors, cfg

    def w(self, name, *shape):
        t = self.t.get(name)
        if t is None or (shape and t.shape != shape):
            raise Refuse("the weights do not hold the layers their settings name")
        return t.astype(self.np.float32, copy=False)

    def linear(self, x, p, bias=True):
        y = x @ self.w(p + ".weight").T
        return y + self.w(p + ".bias") if bias else y

    def norm(self, x, p):
        np = self.np
        m = x.mean(-1, keepdims=True)
        v = ((x - m) ** 2).mean(-1, keepdims=True)
        return (x - m) / np.sqrt(v + self.c["layer_norm_eps"]) * self.w(p + ".weight") + self.w(p + ".bias")

    def sigmoid(self, x):
        np = self.np
        return 1.0 / (1.0 + np.exp(-np.clip(x, -80, 80)))

    def glu(self, x):
        a, b = self.np.split(x, 2, axis=-1)
        return a * self.sigmoid(b)

    def ffn(self, x, p, act):
        y = self.linear(x, p + ".intermediate_dense")
        y = y * self.sigmoid(y) if act == "swish" else self.np.maximum(y, 0)
        return self.linear(y, p + ".output_dense")

    def attention(self, x, p, relative):
        np = self.np
        T, D = x.shape
        H = self.c["num_attention_heads"]
        d = D // H
        q, k, v = (self.linear(x, f"{p}.linear_{n}").reshape(T, H, d) for n in "qkv")
        if relative:
            left, right = self.c["left_max_position_embeddings"], self.c["right_max_position_embeddings"]
            emb = self.w(p + ".distance_embedding.weight", left + right + 1, d)
            at = np.clip(np.arange(T)[None, :] - np.arange(T)[:, None], -left, right) + left
        out = np.empty((T, H, d), dtype=np.float32)
        for h in range(H):                       # a head at a time: a two-minute take stays inside the memory limit
            s = q[:, h] @ k[:, h].T
            if relative:
                s += np.take_along_axis(q[:, h] @ emb.T, at, axis=1)
            s /= np.float32(np.sqrt(d))
            s -= s.max(axis=1, keepdims=True)
            np.exp(s, out=s)
            s /= s.sum(axis=1, keepdims=True)
            out[:, h] = s @ v[:, h]
        return self.linear(out.reshape(T, D), p + ".linear_out")

    def conv(self, x, p):
        np = self.np
        y = self.glu(self.norm(x, p + ".layer_norm") @ self.w(p + ".pointwise_conv1.weight")[:, :, 0].T)
        k = self.w(p + ".depthwise_conv.weight")[:, 0, :]
        n = k.shape[1]
        y = np.concatenate([np.zeros((n - 1, y.shape[1]), np.float32), y])
        y = sum(y[i:len(y) - n + 1 + i] * k[:, i] for i in range(n))
        y = self.norm(y, p + ".depthwise_layer_norm")
        return (y * self.sigmoid(y)) @ self.w(p + ".pointwise_conv2.weight")[:, :, 0].T

    def strided(self, x, p):
        np, c = self.np, self.c
        k, pad, s = self.w(p + ".weight"), c["adapter_stride"] // 2, c["adapter_stride"]
        n = k.shape[2]
        z = np.zeros((pad, x.shape[1]), np.float32)
        y = np.concatenate([z, x, z])
        if len(y) < n:
            raise Refuse("the take is too short for the model")
        rows = range(0, len(y) - n + 1, s)
        return self.glu(np.stack([(k * y[i:i + n].T[None]).sum((1, 2)) for i in rows]) + self.w(p + ".bias"))

    def run(self, f):
        np, c = self.np, self.c
        x = self.linear(self.norm(f, "wav2vec2_bert.feature_projection.layer_norm"),
                        "wav2vec2_bert.feature_projection.projection")
        for i in range(c["num_hidden_layers"]):
            p = f"wav2vec2_bert.encoder.layers.{i}."
            x = x + 0.5 * self.ffn(self.norm(x, p + "ffn1_layer_norm"), p + "ffn1", "swish")
            x = x + self.attention(self.norm(x, p + "self_attn_layer_norm"), p + "self_attn", True)
            x = x + self.conv(x, p + "conv_module")
            x = x + 0.5 * self.ffn(self.norm(x, p + "ffn2_layer_norm"), p + "ffn2", "swish")
            x = self.norm(x, p + "final_layer_norm")
        for i in range(c["num_adapter_layers"] if c["add_adapter"] else 0):
            p = f"wav2vec2_bert.adapter.layers.{i}."
            kept = self.strided(self.norm(x, p + "residual_layer_norm"), p + "residual_conv")
            y = self.strided(self.norm(x, p + "self_attn_layer_norm"), p + "self_attn_conv")
            y = self.attention(y, p + "self_attn", False) + kept
            x = y + self.ffn(self.norm(y, p + "ffn_layer_norm"), p + "ffn", c["adapter_act"])
        z = self.linear(x, "level_to_lm_head.phonemes")
        if z.shape[1] != c["symbols"] or not np.isfinite(z).all():
            raise Refuse("the model's answer is not one number for each of its symbols")
        z = z - z.max(1, keepdims=True)
        return (z - np.log(np.exp(z).sum(1, keepdims=True))).astype(np.float32)


def no_core():
    """Review 2: if this process is killed, the system writes no copy of its memory (the take is in it) to a file. The
    limit is 1 byte, not 0: Linux ignores 0 when a program collects the copies, and 1 stops both ways."""
    import resource
    n = 0 if resource.getrlimit(resource.RLIMIT_CORE)[1] == 0 else 1
    resource.setrlimit(resource.RLIMIT_CORE, (n, n))


def main():
    if not _block_loaded():
        return EXIT_NO_BLOCK
    no_core()
    sys.path[:] = [p for p in sys.path if p and os.path.realpath(p) not in (HERE, ROOT)]
    sys.modules["ctypes"] = None                # the block refuses ctypes; numpy does without it when it cannot be imported
    import numpy as np
    try:
        with open(sys.argv[1], encoding="utf-8") as f:
            req = json.load(f)
        net = Net(np, safetensors(np, read_checked(req["weights"], req["sha256"], req["most"])), req["network"])
        sys.stdout.write('{"ready": true}\n')      # review 2: the take is sent only to a process that said this, so boxed
        sys.stdout.flush()
        x = np.frombuffer(base64.b64decode(sys.stdin.buffer.readline()), dtype="<f4")
        z = net.run(features(np, x))
        said = {"ok": True, "frames": z.shape[0], "symbols": z.shape[1],
                "logp": base64.b64encode(z.astype("<f4").tobytes()).decode("ascii")}
    except Refuse as e:
        said = {"ok": False, "refused": str(e)}
    except MemoryError:
        said = {"ok": False, "refused": "the model needs more memory than this process is given"}
    except Exception as e:                       # noqa: BLE001 - the kind of failure only, never a path or a number of the take
        said = {"ok": False, "refused": f"the model could not be run ({e.__class__.__name__})"}
    sys.stdout.write(json.dumps(said) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
