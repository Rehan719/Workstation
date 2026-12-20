"""W1923 (merged round G55; P6.13 clause 1) - THE DESCRIBE READER'S OWN PROCESS. Started only by
agentic_core/describe/media.py as [python, -s, -B, agentic_core/describe/_media_child.py, <request.json>] through
agentic_core/sandbox/contain.py (an environment built from nothing, CPU and address-space limits, a wall-time timeout)
with the sandbox block's settings and WS_SANDBOX_NET=none. No module imports this file; it imports only the standard
library.

Before anything else it asserts the block is loaded (its sitecustomize is the one in WS_SANDBOX_BLOCK, the network is
none, and a listing of the live tree is refused): otherwise exit 3. It takes the tree and its own folder off sys.path,
reads the request ({kind, path, limits}) and writes one JSON answer line:
{ok: true, facts: {...}, text: <str or null>, content_read: <bool>, not_read: [<what was not read>]} or
{ok: false, refused: <reason>}.

WHAT IS READ, AND NOTHING ELSE. A container's own header fields (an audio file's format, channels, rate and length; a
video's length, tracks and picture size; an ONNX model's version, producer, opsets and graph counts), a table's or a JSON document's shape, a page's visible text, an artefact's
listing or header (a zip's member names and sizes, never extracted; a GGUF model's header and metadata keys; a
safetensors model's tensor table). Nothing in an input is run, loaded, decoded into sound or pictures, followed or
extracted; every read is bounded by the limits the parent sent."""
import json
import os
import struct
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
HERE = os.path.dirname(os.path.realpath(__file__))
EXIT_NO_BLOCK = 3


def _block_loaded():
    block = os.environ.get("WS_SANDBOX_BLOCK") or ""
    if not block or (os.environ.get("WS_SANDBOX_NET") or "").strip().lower() != "none":
        return False
    sc = sys.modules.get("sitecustomize")
    where = os.path.realpath(getattr(sc, "__file__", "") or "")
    if not sc or os.path.dirname(where) != os.path.realpath(block):
        return False
    try:
        os.listdir(ROOT)                         # the live tree is denied: the hook must refuse this
    except PermissionError:
        return True
    except OSError:
        return False
    return False


class _Refuse(Exception):
    pass


def _read(path, most):
    with open(path, "rb") as f:
        return f.read(int(most))


def _u32le(b, o):
    return struct.unpack_from("<I", b, o)[0]


# ── audio ────────────────────────────────────────────────────────────────────────────────────────────────────────
def _riff_chunks(b, start, end, most=4096):
    o, n = start, 0
    while o + 8 <= end and n < most:
        cid, size = b[o:o + 4], _u32le(b, o + 4)
        yield cid, o + 8, size
        o += 8 + size + (size & 1)
        n += 1


def _wav(b, lim):
    if len(b) < 12 or b[:4] != b"RIFF" or b[8:12] != b"WAVE":
        raise _Refuse("it is not a RIFF WAVE file")
    fmt, data = None, None
    for cid, o, size in _riff_chunks(b, 12, len(b)):
        if cid == b"fmt " and size >= 16 and o + 16 <= len(b):
            tag, ch, rate, _bps, _align, bits = struct.unpack_from("<HHIIHH", b, o)
            fmt = {"format_tag": tag, "channels": ch, "sample_rate_hz": rate, "bits_per_sample": bits}
        elif cid == b"data":
            data = min(size, max(0, len(b) - o))
    if not fmt:
        raise _Refuse("it has no format chunk")
    facts = {"container": "wav", **fmt}
    if data is not None and fmt["sample_rate_hz"] and fmt["channels"] and fmt["bits_per_sample"]:
        facts["seconds"] = round(data / (fmt["sample_rate_hz"] * fmt["channels"] * fmt["bits_per_sample"] / 8), 3)
    return facts


def _flac(b, lim):
    if len(b) < 42 or b[:4] != b"fLaC":
        raise _Refuse("it is not a FLAC file")
    if b[4] & 0x7F != 0:
        raise _Refuse("its first metadata block is not STREAMINFO")
    si = b[8:8 + 34]
    rate = (si[10] << 12) | (si[11] << 4) | (si[12] >> 4)
    ch = ((si[12] >> 1) & 0x07) + 1
    bits = (((si[12] & 0x01) << 4) | (si[13] >> 4)) + 1
    total = ((si[13] & 0x0F) << 32) | struct.unpack_from(">I", si, 14)[0]
    facts = {"container": "flac", "channels": ch, "sample_rate_hz": rate, "bits_per_sample": bits}
    if rate and total:
        facts["seconds"] = round(total / rate, 3)
    return facts


def _ogg(b, lim):
    if b[:4] != b"OggS" or len(b) < 28:
        raise _Refuse("it is not an Ogg file")
    nseg = b[26]
    body = 27 + nseg
    pkt = b[body:body + 64]
    facts = {"container": "ogg"}
    rate, skip = None, 0
    if pkt[:7] == b"\x01vorbis" and len(pkt) >= 16:
        facts["codec"] = "vorbis"
        facts["channels"], rate = pkt[11], _u32le(pkt, 12)
    elif pkt[:8] == b"OpusHead" and len(pkt) >= 16:
        facts["codec"] = "opus"
        facts["channels"], skip = pkt[9], struct.unpack_from("<H", pkt, 10)[0]
        rate = 48000
        facts["input_rate_hz"] = _u32le(pkt, 12)
    elif pkt[:4] == b"\x7fFLA":
        facts["codec"] = "flac"
    if rate:
        facts["sample_rate_hz"] = rate if facts.get("codec") != "opus" else facts.pop("input_rate_hz")
        last = b.rfind(b"OggS", max(0, len(b) - 65536))
        if last >= 0 and last + 14 <= len(b):
            gran = struct.unpack_from("<q", b, last + 6)[0]
            if gran > 0:
                facts["seconds"] = round(max(0, gran - skip) / (48000 if facts["codec"] == "opus" else rate), 3)
    return facts


_MP3_RATES = {3: (44100, 48000, 32000), 2: (22050, 24000, 16000), 0: (11025, 12000, 8000)}
_MP3_KBPS_V1_L3 = (0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320)
_MP3_KBPS_V2_L3 = (0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160)


def _mp3(b, lim):
    o = 0
    if b[:3] == b"ID3" and len(b) >= 10:
        o = 10 + ((b[6] & 0x7F) << 21 | (b[7] & 0x7F) << 14 | (b[8] & 0x7F) << 7 | (b[9] & 0x7F))
    for _ in range(4096):
        if o + 4 > len(b) or (b[o] == 0xFF and (b[o + 1] & 0xE0) == 0xE0):
            break
        o += 1
    if o + 4 > len(b) or not (b[o] == 0xFF and (b[o + 1] & 0xE0) == 0xE0):
        raise _Refuse("no MPEG audio frame was found near its start")
    ver, layer = (b[o + 1] >> 3) & 3, (b[o + 1] >> 1) & 3
    bi, ri, mode = b[o + 2] >> 4, (b[o + 2] >> 2) & 3, b[o + 3] >> 6
    if ver == 1 or ri == 3 or layer != 1 or bi in (0, 15):
        raise _Refuse("its first frame is not an MPEG layer III frame this reader takes")
    rate = _MP3_RATES[ver][ri]
    kbps = (_MP3_KBPS_V1_L3 if ver == 3 else _MP3_KBPS_V2_L3)[bi]
    facts = {"container": "mp3", "sample_rate_hz": rate, "channels": 1 if mode == 3 else 2,
             "first_frame_kbps": kbps}
    side = (32 if mode != 3 else 17) if ver == 3 else (17 if mode != 3 else 9)
    x = o + 4 + side
    if b[x:x + 4] in (b"Xing", b"Info") and x + 12 <= len(b) and struct.unpack_from(">I", b, x + 4)[0] & 1:
        frames = struct.unpack_from(">I", b, x + 8)[0]
        facts["seconds"] = round(frames * (1152 if ver == 3 else 576) / rate, 3)
    else:
        facts["seconds_by_bit_rate"] = round((len(b) - o) * 8 / (kbps * 1000), 3)
    return facts


def _varint(b, o):
    n, shift = 0, 0
    while True:
        if o >= len(b) or shift > 63:
            raise _Refuse("a protobuf number runs past its end")
        c = b[o]
        n |= (c & 0x7F) << shift
        o += 1
        if not c & 0x80:
            return n, o
        shift += 7


def _fields(b, start, end, most):
    o, n = start, 0
    while o < end:
        n += 1
        if n > most:
            raise _Refuse(f"it holds more than {most:,} fields")
        key, o = _varint(b, o)
        num, wt = key >> 3, key & 7
        if wt == 0:
            v, o = _varint(b, o)
            yield num, wt, v
        elif wt == 2:
            ln, o = _varint(b, o)
            if o + ln > end:
                raise _Refuse("a protobuf field runs past its end")
            yield num, wt, (o, o + ln)
            o += ln
        elif wt == 1:
            o += 8
        elif wt == 5:
            o += 4
        else:
            raise _Refuse("a protobuf field of a kind ONNX does not use")


def _onnx(b, lim):
    most = int(lim["members"]) * 10
    facts = {"format": "onnx", "opsets": []}
    for num, wt, v in _fields(b, 0, len(b), most):
        if num == 1 and wt == 0:
            facts["ir_version"] = v
        elif num == 2 and wt == 2:
            facts["producer_name"] = b[v[0]:v[1]].decode("utf-8", errors="replace")[:120]
        elif num == 3 and wt == 2:
            facts["producer_version"] = b[v[0]:v[1]].decode("utf-8", errors="replace")[:60]
        elif num == 7 and wt == 2:
            counts = {1: 0, 5: 0, 11: 0, 12: 0}
            for gnum, _gwt, _gv in _fields(b, v[0], v[1], most):
                if gnum in counts:
                    counts[gnum] += 1
            facts.update(nodes=counts[1], initializers=counts[5], inputs=counts[11], outputs=counts[12])
        elif num == 8 and wt == 2:
            dom, ver = "", None
            for onum, owt, ov in _fields(b, v[0], v[1], 16):
                if onum == 1 and owt == 2:
                    dom = b[ov[0]:ov[1]].decode("utf-8", errors="replace")[:80]
                elif onum == 2 and owt == 0:
                    ver = ov
            facts["opsets"].append({"domain": dom or "ai.onnx", "version": ver})
    if "ir_version" not in facts or "nodes" not in facts:
        raise _Refuse("it does not read as an ONNX model (no version or no graph)")
    return facts


# ── video (and the MP4 family's audio) ────────────────────────────────────────────────────────────────────────────
_BOX_CONTAINERS = {b"moov", b"trak", b"mdia", b"minf", b"stbl", b"edts"}


def _boxes(b, start, end, depth, out, lim, count):
    o = start
    while o + 8 <= end:
        count[0] += 1
        if count[0] > int(lim["boxes"]):
            raise _Refuse(f"it has more than {lim['boxes']:,} boxes")
        size, typ = struct.unpack_from(">I", b, o)[0], b[o + 4:o + 8]
        hdr = 8
        if size == 1 and o + 16 <= end:
            size, hdr = struct.unpack_from(">Q", b, o + 8)[0], 16
        elif size == 0:
            size = end - o
        if size < hdr:
            break
        out.append((typ, o + hdr, min(o + size, end), depth))
        if typ in _BOX_CONTAINERS and depth < int(lim["depth"]):
            _boxes(b, o + hdr, min(o + size, end), depth + 1, out, lim, count)
        o += size


def _mp4(b, lim):
    if len(b) < 12 or b[4:8] != b"ftyp":
        raise _Refuse("it is not an MP4 or QuickTime file")
    boxes = []
    _boxes(b, 0, len(b), 0, boxes, lim, [0])
    facts = {"container": "mp4", "brand": b[8:12].decode("latin-1").strip()}
    tracks, handlers, dims = 0, [], []
    for typ, o, end, _d in boxes:
        if typ == b"mvhd" and o + 4 <= end:
            ver = b[o]
            if ver == 1 and o + 32 <= end:
                scale, dur = struct.unpack_from(">IQ", b, o + 20)
            elif o + 20 <= end:
                scale, dur = struct.unpack_from(">II", b, o + 12)
            else:
                continue
            if scale:
                facts["seconds"] = round(dur / scale, 3)
        elif typ == b"trak":
            tracks += 1
        elif typ == b"hdlr" and o + 12 <= end:
            handlers.append(b[o + 8:o + 12].decode("latin-1"))
        elif typ == b"tkhd" and o + 4 <= end:
            at = o + (88 if b[o] == 1 else 76)
            if at + 8 <= end:
                w, h = struct.unpack_from(">II", b, at)
                if w or h:
                    dims.append([w >> 16, h >> 16])
    facts["tracks"] = tracks
    facts["video_tracks"] = handlers.count("vide")
    facts["sound_tracks"] = handlers.count("soun")
    if dims:
        facts["picture_size"] = dims[0]
    return facts


def _avi(b, lim):
    if len(b) < 12 or b[:4] != b"RIFF" or b[8:12] != b"AVI ":
        raise _Refuse("it is not an AVI file")
    at = b.find(b"avih", 12, min(len(b), 4096))
    facts = {"container": "avi"}
    if at > 0 and at + 8 + 40 <= len(b):
        usec, _mbps, _pad, _flags, frames, _init, streams, _buf, w, h = struct.unpack_from("<10I", b, at + 8)
        facts.update(streams=streams, picture_size=[w, h])
        if usec and frames:
            facts["seconds"] = round(frames * usec / 1_000_000, 3)
    return facts


def _matroska(b, lim):
    if b[:4] != b"\x1a\x45\xdf\xa3":
        raise _Refuse("it is not a Matroska or WebM file")
    head = b[:64]
    return {"container": "webm" if b"webm" in head else "matroska"}


# ── data ─────────────────────────────────────────────────────────────────────────────────────────────────────────
def _text_of(b, lim):
    try:
        return b.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise _Refuse("it is not UTF-8 text")


def _table(b, lim, delim):
    import csv
    import io
    csv.field_size_limit(int(lim["field_chars"]))
    rows = csv.reader(io.StringIO(_text_of(b, lim)), delimiter=delim)
    header, n, numeric, cols = None, 0, [], 0
    for row in rows:
        if header is None:
            header = [c.strip()[:80] for c in row][:int(lim["columns"])]
            cols = len(row)
            numeric = [0] * len(header)
            continue
        n += 1
        if n > int(lim["rows"]):
            raise _Refuse(f"it has more than {lim['rows']:,} rows")
        if n <= 1000:
            for i, cell in enumerate(row[:len(header)]):
                try:
                    float(cell.replace(",", ""))
                    numeric[i] += 1
                except ValueError:
                    pass
    if header is None:
        raise _Refuse("it holds no rows")
    seen = min(n, 1000)
    kinds = [("numbers" if seen and numeric[i] == seen else "text") for i in range(len(header))]
    facts = {"format": "csv" if delim == "," else "tsv", "rows": n, "columns": cols,
             "column_names": header, "column_kinds": kinds}
    text = (f"A table of {n} row(s) and {cols} column(s): "
            + "; ".join(f"{h or '(unnamed)'} ({k})" for h, k in zip(header, kinds)) + ".")
    return facts, text


def _depth(v, most, d=0):
    if d > most:
        raise _Refuse(f"it nests deeper than {most}")
    if isinstance(v, dict):
        for x in v.values():
            _depth(x, most, d + 1)
    elif isinstance(v, list):
        for x in v:
            _depth(x, most, d + 1)


def _json(b, lim):
    v = json.loads(_text_of(b, lim))
    _depth(v, int(lim["depth"]))
    facts = {"format": "json", "top": type(v).__name__}
    if isinstance(v, dict):
        facts["keys"] = [str(k)[:80] for k in list(v)[:50]]
        text = f"A JSON object with {len(v)} key(s): " + ", ".join(facts["keys"]) + "."
    elif isinstance(v, list):
        facts["items"] = len(v)
        first = v[0] if v and isinstance(v[0], dict) else None
        if first is not None:
            facts["item_keys"] = [str(k)[:80] for k in list(first)[:50]]
        text = (f"A JSON list of {len(v)} item(s)"
                + (f", the first with key(s): {', '.join(facts['item_keys'])}." if first is not None else "."))
    else:
        text = f"A JSON {type(v).__name__}."
    return facts, text


def _jsonl(b, lim):
    n, keys = 0, None
    for line in _text_of(b, lim).splitlines():
        if not line.strip():
            continue
        n += 1
        if n > int(lim["rows"]):
            raise _Refuse(f"it has more than {lim['rows']:,} lines")
        v = json.loads(line)
        _depth(v, int(lim["depth"]))
        if keys is None and isinstance(v, dict):
            keys = [str(k)[:80] for k in list(v)[:50]]
    facts = {"format": "jsonl", "records": n, "first_keys": keys or []}
    return facts, f"{n} JSON record(s), one a line" + (f", the first with key(s): {', '.join(keys)}." if keys else ".")


# ── a web page's text ────────────────────────────────────────────────────────────────────────────────────────────
def _html(b, lim):
    from html.parser import HTMLParser

    class P(HTMLParser):
        def __init__(self):
            super().__init__(convert_charrefs=True)
            self.skip, self.parts, self.title, self.in_title, self.links = 0, [], [], False, 0

        def handle_starttag(self, tag, attrs):
            if tag in ("script", "style", "noscript", "template", "iframe", "object", "embed", "svg"):
                self.skip += 1
            elif tag == "title":
                self.in_title = True
            elif tag == "a":
                self.links += 1

        def handle_endtag(self, tag):
            if tag in ("script", "style", "noscript", "template", "iframe", "object", "embed", "svg") and self.skip:
                self.skip -= 1
            elif tag == "title":
                self.in_title = False

        def handle_data(self, data):
            if self.in_title:
                self.title.append(data)
            elif not self.skip and data.strip():
                self.parts.append(" ".join(data.split()))

    p = P()
    p.feed(b.decode("utf-8", errors="replace"))
    text = "\n".join(p.parts)[:int(lim["chars"])]
    title = " ".join("".join(p.title).split())[:300]
    return {"format": "html", "title": title, "links_seen_not_followed": p.links, "chars": len(text)}, text


# ── an app or model artefact: its listing or header, never run, loaded or extracted ─────────────────────────────
def _zip(b, lim, path):
    import zipfile
    try:
        z = zipfile.ZipFile(path)
    except zipfile.BadZipFile:
        raise _Refuse("its zip directory could not be read")
    infos = z.infolist()
    if len(infos) > int(lim["members"]):
        raise _Refuse(f"it lists more than {lim['members']:,} members")
    names = [i.filename[:200] for i in infos]
    pickled = [n for n in names if n.lower().endswith((".pkl", ".pickle")) or n.lower().endswith("/data.pkl")]
    facts = {"format": "zip listing", "members": len(infos), "uncompressed_bytes": sum(i.file_size for i in infos),
             "first_members": names[:40], "pickled_members": pickled[:20]}
    return facts


def _gguf_str(b, o, lim):
    n = struct.unpack_from("<Q", b, o)[0]
    if n > int(lim["field_chars"]):
        raise _Refuse("a GGUF string is longer than the reader's limit")
    return b[o + 8:o + 8 + n].decode("utf-8", errors="replace"), o + 8 + n


_GGUF_FIXED = {0: 1, 1: 1, 2: 2, 3: 2, 4: 4, 5: 4, 6: 4, 7: 1, 10: 8, 11: 8, 12: 8}


def _gguf_skip(b, o, t, lim):
    if t in _GGUF_FIXED:
        return o + _GGUF_FIXED[t], None
    if t == 8:
        s, o = _gguf_str(b, o, lim)
        return o, s
    if t == 9:
        et, cnt = struct.unpack_from("<IQ", b, o)
        o += 12
        if cnt > int(lim["array_items"]):
            raise _Refuse("a GGUF array is longer than the reader's limit")
        if et in _GGUF_FIXED:
            return o + _GGUF_FIXED[et] * cnt, None
        for _ in range(cnt):
            o, _v = _gguf_skip(b, o, et, lim)
        return o, None
    raise _Refuse(f"a GGUF value of an unknown type ({t})")


def _gguf(b, lim):
    if b[:4] != b"GGUF" or len(b) < 24:
        raise _Refuse("it is not a GGUF model file")
    ver, tensors, kvs = struct.unpack_from("<IQQ", b, 4)
    if kvs > int(lim["members"]):
        raise _Refuse("its metadata has more keys than the reader's limit")
    o, keys, said = 24, [], {}
    for _ in range(kvs):
        k, o = _gguf_str(b, o, lim)
        t = _u32le(b, o)
        o, v = _gguf_skip(b, o + 4, t, lim)
        keys.append(k[:120])
        if k in ("general.architecture", "general.name", "general.license") and isinstance(v, str):
            said[k] = v[:200]
    return {"format": "gguf", "version": ver, "tensors": tensors, "metadata_keys": len(keys),
            "first_metadata_keys": keys[:40], **said}


def _safetensors(b, lim):
    if len(b) < 8:
        raise _Refuse("it is too short to be a safetensors file")
    n = struct.unpack_from("<Q", b, 0)[0]
    if n > int(lim["header_bytes"]) or 8 + n > len(b):
        raise _Refuse("its header is longer than the reader's limit or than the file")
    head = json.loads(b[8:8 + n].decode("utf-8"))
    if not isinstance(head, dict):
        raise _Refuse("its header is not a table")
    meta = head.pop("__metadata__", None)
    params, dtypes = 0, set()
    for v in head.values():
        if isinstance(v, dict):
            dtypes.add(str(v.get("dtype"))[:16])
            c = 1
            for d in v.get("shape") or []:
                c *= int(d)
            params += c
    #  review 1 (G55): the kinds listed are bounded like every other list here (a header of 300,000 made-up kinds
    #  overran the answer's cap); their count is said whole
    return {"format": "safetensors", "tensors": len(head), "parameters": params, "dtypes": sorted(dtypes)[:40],
            "dtype_count": len(dtypes),
            "metadata_keys": sorted(str(k)[:80] for k in (meta or {}))[:40]}


# ── the request ──────────────────────────────────────────────────────────────────────────────────────────────────
NO_CONTENT = {"audio": "the sound itself (no words were heard: nothing here transcribes)",
              "video": "the pictures and the sound (nothing here watches or listens)",
              "artefact": "what it does (it was never run, loaded or extracted)"}


def _answer(kind, path, lim):
    b = _read(path, int(lim["bytes"]) + 1)
    if len(b) > int(lim["bytes"]):
        raise _Refuse(f"it is larger than {lim['bytes']:,} bytes")
    text, not_read = None, []
    if kind == "wav":
        facts, medium = _wav(b, lim), "audio"
    elif kind == "flac":
        facts, medium = _flac(b, lim), "audio"
    elif kind == "ogg":
        facts, medium = _ogg(b, lim), "audio"
    elif kind == "mp3":
        facts, medium = _mp3(b, lim), "audio"
    elif kind == "onnx":
        facts, medium = _onnx(b, lim), "artefact"
    elif kind in ("mp4", "m4a"):
        facts, medium = _mp4(b, lim), ("audio" if kind == "m4a" else "video")
    elif kind == "avi":
        facts, medium = _avi(b, lim), "video"
    elif kind == "matroska":
        facts, medium = _matroska(b, lim), "video"
    elif kind == "csv":
        (facts, text), medium = _table(b, lim, ","), "data"
    elif kind == "tsv":
        (facts, text), medium = _table(b, lim, "\t"), "data"
    elif kind == "json":
        (facts, text), medium = _json(b, lim), "data"
    elif kind == "jsonl":
        (facts, text), medium = _jsonl(b, lim), "data"
    elif kind == "html":
        (facts, text), medium = _html(b, lim), "web"
    elif kind == "zip":
        facts, medium = _zip(b, lim, path), "artefact"
    elif kind == "gguf":
        facts, medium = _gguf(b, lim), "artefact"
    elif kind == "safetensors":
        facts, medium = _safetensors(b, lim), "artefact"
    else:
        raise _Refuse(f"no reader of the kind {kind!r}")
    if medium in NO_CONTENT:
        not_read.append(NO_CONTENT[medium])
    return {"ok": True, "facts": facts, "text": text, "content_read": text is not None, "not_read": not_read}


def main(argv):
    if not _block_loaded():
        sys.stderr.write("describe reader: refused: the sandbox block is not loaded with the network none\n")
        sys.stderr.flush()
        os._exit(EXIT_NO_BLOCK)
    sys.path[:] = [p for p in sys.path if p and os.path.realpath(p) not in (ROOT, HERE)]
    try:
        with open(argv[1], "rb") as f:
            req = json.loads(f.read(65536).decode("utf-8"))
        ans = _answer(req["kind"], req["path"], req["limits"])
    except _Refuse as r:
        ans = {"ok": False, "refused": str(r)}
    except MemoryError:
        ans = {"ok": False, "refused": "it needed more memory than the reader's ceiling", "limit": "memory"}
    except RecursionError:
        ans = {"ok": False, "refused": "it nests deeper than the reader follows"}
    except Exception as e:                               # noqa: BLE001 - the reader's failure, said by its kind
        ans = {"ok": False, "refused": f"the reader could not read it ({e.__class__.__name__})"}
    sys.stdout.write(json.dumps(ans, ensure_ascii=True, separators=(",", ":")) + "\n")
    sys.stdout.flush()


if __name__ == "__main__":
    main(sys.argv)
