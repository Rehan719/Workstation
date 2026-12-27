"""The release image's own server with the shares lifted (G195; FU-3473), for the heavy-caps job of
.github/workflows/heavy_tools_live.yml ONLY. The product never loads this file and the image does not hold it: the job
hands it to a second container of the image, which it removes.

agentic_core/overload.py lets everyone not signed in work 4 changes at once between them, whatever the limit is. So the
limit itself (WRITES_AT_ONCE) cannot be measured from outside without accounts. Here, in this one process, the people not
signed in may hold every place a read may take (the bound itself, IN_HAND, stays as it is shipped) and 64 changes may be
worked at once. No switch is set, nothing is written, and the server is otherwise the image's own."""
import os
import sys

sys.path.insert(0, os.getcwd())                 # /app, where the image keeps the platform

import uvicorn  # noqa: E402

from agentic_core import overload  # noqa: E402

overload.OPEN_IN_HAND = overload.IN_HAND
overload.WRITES_AT_ONCE = overload.CALLER_WRITES = 64

if __name__ == "__main__":
    uvicorn.run("agentic_core.app_mvp:app", host=os.environ.get("CAPS_HOST", "0.0.0.0"), port=int(os.environ.get("PORT", "8000")))
