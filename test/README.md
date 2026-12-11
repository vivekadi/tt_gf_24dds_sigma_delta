# Simulation

`test.py` drives only the public interface. The four tests cover DDS control,
PDM density/spectrum, synchronous blanking and concurrent serial popcount.

| Command | Model |
| --- | --- |
| `make test` | RTL |
| `make synth-test` | Generic synthesized logic |
| `make -C test GATES=yes` | GF180 cell netlist |

The gate-level test uses `PDK_ROOT` and `test/gate_level_netlist.v`, with GF180
standard-cell models and VPWR/VGND connections under `GL_TEST`.

See [protocols and measurements](../docs/info.md).
