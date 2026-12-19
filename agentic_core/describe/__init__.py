"""W1923 and W1924 (merged round G55; P6.13 clauses 1-3) - DESCRIBE IN EVERY MEDIUM THE VISION NAMES.

media.py      the readers, one per medium (audio, video, data, a web page's text, an app or model artefact): each input
              is UNTRUSTED, read by a local engine in a contained process (bounded in size and time, the network none)
              or recorded as "received, not read" with the reason; nothing is ever executed, loaded or followed.
web.py        a web page fetched by its address: off unless the machine's DESCRIBE_WEB_FETCH is exactly "true", through
              the one perimeter's HEAD (agentic_core/mcp/perimeter.py), public addresses only, no redirect followed.
_media_child.py  the reader's own process (standard library only), started only by media.py.
"""
