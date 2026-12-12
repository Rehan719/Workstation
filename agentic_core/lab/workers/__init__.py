"""W3012 (OS-04a, P15.13; merged round G09): the adapters a worker environment's process loads by file path
(agentic_core/lab/ext_runner.py). Each is named by a lock in locks/worker/ and runs only in that library's own
contained process, never inside the product's. None is here until a library's round (G13, G25, G40) adds its own."""
