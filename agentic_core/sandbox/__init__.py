"""W2008 (P7.8; merged round N05) - the loop's sandbox: runner.py (a worker-only build in a temporary copy of the tree,
for a job of kind loop_sandbox_build), contain.py (the one child-process envelope), commands.json (the only commands it
runs) and sitecustomize_block.py (a best-effort socket block for its Python commands). It never commits, pushes,
merges, tags or touches a remote; promotion stays outside the product (the chain lands a package, CI runs, the Owner
merges)."""
