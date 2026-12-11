# Verification

Install `requirements.txt` in a virtual environment, then run `make` here or
`make test` from the repository root. `test.py` uses only top-level IO and
can run unchanged on the hardened netlist via `make GATES=yes`.

For GF180 gate-level simulation, set `PDK_ROOT`, place the generated netlist
at `test/gate_level_netlist.v`, and use the official workflow's library
revision. The testbench adds VPWR/VGND under GL_TEST. The GDS action supplies
these dependencies in CI.

See ../docs/info.md for coverage and spectral measurement definitions.
