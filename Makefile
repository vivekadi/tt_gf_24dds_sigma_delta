.PHONY: test lint synth synth-test check clean

test:
	$(MAKE) -C test
	python3 -m cocotb_tools.check_results test/results.xml

lint:
	verilator --lint-only --Wall --top-module tt_um_dds_sigmadelta src/tt_um_dds_sigmadelta.v src/popcount128_serial.v

synth:
	mkdir -p build
	yosys -Q -T -l build/synthesis.log scripts/synth.ys

synth-test: synth
	$(MAKE) -C test VERILOG_SOURCES="$(CURDIR)/build/generic_netlist.v $(CURDIR)/test/tb.v" SIM_BUILD=sim_build/generic
	python3 -m cocotb_tools.check_results test/results.xml

check: lint test synth-test

clean:
	$(MAKE) -C test clean
