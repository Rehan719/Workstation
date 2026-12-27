"""Second review of G156: the Qur'an text's publisher is read as a stream (bounded in bytes and in time), so a stand-in
client that answers get() is given stream() over it: `_Client.stream = publisher_stand_in.stream`."""
import json


class _Open:
    def __init__(self, asked):
        self._asked = asked

    async def __aenter__(self):
        resp = await self._asked

        class _Streamed:
            @staticmethod
            def raise_for_status():
                return resp.raise_for_status()

            @staticmethod
            async def aiter_bytes():
                yield json.dumps(resp.json()).encode("utf-8")
        return _Streamed()

    async def __aexit__(self, *a):
        return False


def stream(self, method, url, *a, **k):
    assert method == "GET", method
    return _Open(self.get(url, *a, **k))
