// W2212 (merged round G28 (R07); P9.12) - WHAT A 3D MODEL MUST BE BEFORE THE VIEWER READS IT. A model file is untrusted
// data. It is read only when docs/MODELS.json lists it: local (a path under /models/ on this platform: no scheme, no
// host, no "..", no query), licensed or authored, with its own row of docs/SOURCES.json (sources_row), and no larger
// than the file's max_bytes. Its bytes are then checked before anything parses them: the size again, the binary glTF 2.0
// header, a JSON chunk that is readable and bounded, and NO URI on any buffer or image (a self-contained file: reading
// it fetches nothing). Nothing in a model is ever run: it is parsed as data and drawn, or refused with the reason.
import MODELS from '../../../../../docs/MODELS.json';

export interface ModelRow {
  id: string; kind: 'placeholder' | 'glb'; path: string | null; bytes: number | null; licence: string;
  sources_row: string; label?: string; scene_label?: string; authored_in?: string;
}
export interface ModelManifest { max_bytes: number; outside_hosts: string[]; accepted: { licences: string[]; path_prefix: string }; rows: ModelRow[] }

/** The one list of models (docs/MODELS.json), read at build time. */
export const MANIFEST = MODELS as unknown as ModelManifest;

export type Verdict = { ok: true; row: ModelRow } | { ok: false; why: string };
export type BytesVerdict = { ok: true } | { ok: false; why: string };

const LOCAL = /^\/models\/[A-Za-z0-9][A-Za-z0-9._-]{0,119}\.glb$/;

/** The row a model id names, checked: refused at load with the reason when anything is missing or not local. */
export function checkRow(manifest: ModelManifest, id: string, sourceIds?: Set<string>): Verdict {
  const row = manifest.rows.find(r => r.id === id);
  if (!row) return { ok: false, why: `refused: "${id}" is not a row of docs/MODELS.json, so it is not loaded` };
  if (!row.sources_row || (sourceIds && !sourceIds.has(row.sources_row))) {
    return { ok: false, why: `refused: "${id}" has no row of docs/SOURCES.json, so it is not loaded` };
  }
  if (!manifest.accepted.licences.includes(row.licence)) {
    return { ok: false, why: `refused: "${id}" carries no licence this platform accepts (${row.licence})` };
  }
  if (row.kind === 'placeholder') return row.path === null ? { ok: true, row } : { ok: false, why: 'refused: a placeholder names no file' };
  const path = String(row.path ?? '');
  if (!LOCAL.test(path) || path.includes('..') || path.includes('://') || path.includes('\\')) {
    return { ok: false, why: `refused: "${id}" is not a local file under ${manifest.accepted.path_prefix} (nothing outside the platform is fetched)` };
  }
  if (typeof row.bytes !== 'number' || row.bytes <= 0 || row.bytes > manifest.max_bytes) {
    return { ok: false, why: `refused: "${id}" is larger than ${manifest.max_bytes} bytes, or its size is not stated` };
  }
  return { ok: true, row };
}

/** The bytes of a listed .glb, checked before anything parses them. */
export function checkBytes(buf: ArrayBuffer, maxBytes: number): BytesVerdict {
  if (buf.byteLength > maxBytes) return { ok: false, why: `refused: the file is larger than ${maxBytes} bytes` };
  if (buf.byteLength < 20) return { ok: false, why: 'refused: the file is not a binary glTF' };
  const v = new DataView(buf);
  if (v.getUint32(0, true) !== 0x46546c67 || v.getUint32(4, true) !== 2) {
    return { ok: false, why: 'refused: the file is not a binary glTF 2.0' };
  }
  if (v.getUint32(8, true) !== buf.byteLength) return { ok: false, why: 'refused: the file says another length than it has' };
  const len = v.getUint32(12, true);
  if (v.getUint32(16, true) !== 0x4e4f534a || len <= 0 || 20 + len > buf.byteLength || len > 1024 * 1024) {
    return { ok: false, why: 'refused: the file\'s description cannot be read within its bounds' };
  }
  // G28 review 1 - EVERY CHUNK IS WALKED, as the loader walks them: the loader reads the LAST JSON chunk it meets, so a
  // second JSON chunk (one that could carry a URI the first does not) is refused, as is a chunk that overruns the file
  for (let at = 20 + len, n = 1; at < buf.byteLength; n += 1) {
    if (at + 8 > buf.byteLength || n > 8) return { ok: false, why: 'refused: the file\'s chunks cannot be read within its bounds' };
    const clen = v.getUint32(at, true);
    if (v.getUint32(at + 4, true) === 0x4e4f534a) return { ok: false, why: 'refused: the file holds more than one description (JSON chunk)' };
    if (at + 8 + clen > buf.byteLength) return { ok: false, why: 'refused: the file\'s chunks cannot be read within its bounds' };
    at += 8 + clen;
  }
  let doc: { buffers?: { uri?: unknown }[]; images?: { uri?: unknown }[] };
  try {
    doc = JSON.parse(new TextDecoder('utf-8', { fatal: true }).decode(new Uint8Array(buf, 20, len)));
  } catch {
    return { ok: false, why: 'refused: the file\'s description is not readable JSON' };
  }
  const uris = [...(doc.buffers ?? []), ...(doc.images ?? [])].filter(x => x && x.uri !== undefined);
  if (uris.length) return { ok: false, why: 'refused: the file points at another file or address (a URI); only a self-contained file is read' };
  return { ok: true };
}
