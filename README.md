# SBN Data Quality

Consolidated, run-level **data-quality (DQ) analysis for SBND and ICARUS**, across
multiple reconstruction sources (**Pandora** and **SPINE**).

The package implements the SBN data-quality methodology (following the ICARUS
single-detector oscillation analysis, [DocDB 42799](https://sbn-docdb.fnal.gov/cgi-bin/sso/ShowDocument?docid=42799)):
for a list of reconstructed quantities, the per-DAQ-run mean is compared against a
global mean and standard deviation derived from whitelisted runs, and runs whose
metric deviates by more than 3σ are flagged as bad.

## Status

The full pipeline is implemented and unit-tested **end to end on synthetic data**;
it is ready to be pointed at real CAF files once branch names are validated
(see [extraction/README.md](extraction/README.md)). Modules:

- `extraction` — C++ `extract_caf` tool (CAF → flat ntuple) + a Python runner.
- `io` — uproot/parquet flat-ntuple reader.
- `aggregation` — per-event table → per-run means, event counts, POT.
- `config` — pydantic schema + shipped `configs/sbnd.yaml`, `configs/icarus.yaml`.
- `metadata` — `RunMetadata`, whitelist evaluation, and CSV/SQLite/Postgres sources.
- `flagging` — global statistics, σ-band and absolute-window flagging.
- `analysis` — the `run_analysis` pipeline tying it together.
- `reporting` — bad-run CSV and JSON summaries.
- `plotting` — variation plots (σ bands), flagged-run frequency, cumulative-POT studies.
- `cli` — `sbn-dq validate-config` and `sbn-dq run`.

## Architecture

| Stage | Language | Role |
|-------|----------|------|
| Extraction | C++/ROOT | Read CAF `recTree`, reduce nested vectors to per-event metrics, write a flat ntuple. |
| Aggregation | Python | Read the flat ntuple, aggregate to per-run means. |
| Metadata / whitelist | Python | Pull run duration, DAQ components, config, voltages; build the whitelist. |
| Flagging | Python | Global mean/σ, 3σ outliers, voltage windows, event-count floor. |
| Plotting / reports | Python | Variation plots, flagged-run frequency, cumulative-POT studies. |

Behaviour is driven by per-detector × per-source YAML configuration validated with
pydantic.

## Usage

```bash
# 1. (on a node with ROOT + sbnanaobj) reduce CAFs to a flat ntuple
extraction/cpp/build/extract_caf events.root input1.caf.root input2.caf.root

# 2. validate a configuration
sbn-dq validate-config --config configs/sbnd.yaml

# 3. run the analysis (whitelist needs a metadata DB; omit with --no-metadata)
sbn-dq run --config configs/sbnd.yaml \
           --input events.root \
           --metadata-location runinfo.db \
           --output-dir results/
```

Outputs: `results/bad_runs.csv`, `results/summary.json`, and `results/plots/*.pdf`.

Programmatic use:

```python
from sbn_data_quality.analysis import run_analysis
from sbn_data_quality.config import load_detector_config
from sbn_data_quality.io import read_event_table

config = load_detector_config("configs/sbnd.yaml")
events = read_event_table("events.root", tree=config.event_tree)
result = run_analysis(events, config)            # add metadata=... for whitelisting
print(result.flagged_runs())
```

## Development

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

ruff check .
ruff format --check .
mypy
pytest --cov
```

Standards: NumPy-style docstrings, full type annotations, `ruff` (lint + format),
`mypy --strict`, and `pytest`.
