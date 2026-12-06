# emi-cmb-generator

Python scripts that build Reason combinator (`.cmb`) files holding External MIDI Instrument devices,
with knobs and switches mapped to the instruments' CCs, channel and other targets.

The file format was worked out from sample files saved by Reason. `check_samples.py` rebuilds the
samples in this folder and checks that the output matches them byte for byte.

- `iff.py` reads and writes the chunked container format.
- `cmb.py` builds a combinator: instruments, mappings, names and panel layout.
- `make_model_cycles.py` builds a combinator with a control for every CC an Elektron Model:Cycles
  track recognizes (CC numbers from Appendix A of its manual). Settings are at the top of the file.
  Control names and positions are read from `Model Cycles.cmb`, so a hand-edited layout is kept.
- `template.cmb` is the single-instrument sample the other files are built from.

Run with `python -I make_model_cycles.py` or `python -I check_samples.py`. Output goes to
`Model Cycles (generated).cmb`.
