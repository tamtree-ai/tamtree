# tamtree-exec

Tamtree's code execution core: `run_code` (the Python and JavaScript launchers,
their JSON protocol and error copy) and the sandbox it runs under.

It is shared by the two drivers that execute a Code step: the product's
subprocess runtime and the App Runtime agent. The sandbox is a security
boundary, so it has exactly one implementation.

Standard library only. It depends on no other package, Tamtree or otherwise.
