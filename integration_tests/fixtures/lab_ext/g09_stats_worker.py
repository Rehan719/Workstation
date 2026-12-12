"""G09 (W3012) - a synthetic worker adapter for the guard: the standard library only, run by agentic_core/lab/ext_runner.py
in its own contained process. handle() answers the mean of the numbers it is sent, and says whether it could open a
socket (the network is none, so it cannot) and read the live tree (denied)."""
import os
import socket
import statistics
import sys


def handle(request):
    nums = [float(x) for x in request.get("numbers") or []]
    try:
        socket.create_connection(("127.0.0.1", 9), timeout=1).close()
        net = "connected"
    except Exception as e:                      # noqa: BLE001 - the block's refusal is the answer
        net = "refused: " + str(e)[:120]
    return {"mean": statistics.fmean(nums) if nums else None, "network": net,
            "in_product_process": "agentic_core.app_mvp" in sys.modules, "pid_is_child": os.getpid() != int(
                request.get("parent_pid") or -1)}
