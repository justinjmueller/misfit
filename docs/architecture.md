# Architecture

The analysis is a linear pipeline of small, independently testable stages. Only
the first stage is C++; everything after it is pure, typed Python driven by a
single YAML configuration per detector × reconstruction source.

```
CAF files
   │  (C++) extraction/cpp/extract_caf  — nested StandardRecord → per-event scalars
   ▼
flat per-event ntuple (data_validation_tree)
   │  io.read_event_table  (uproot / parquet)
   ▼
per-event DataFrame
   │  aggregation.aggregate_per_run  — mean per variable, event count, summed POT
   ▼
RunMetrics  ──────────────┐
                          │
run metadata (DB/CSV)     │  metadata.build_metadata_source → RunMetadata
   │  metadata.build_whitelist (config.whitelist)
   ▼                      │
whitelist (set[int])      │
                          ▼
        flagging.evaluate_variable  (per variable: σ band or fixed window,
        analysis.run_analysis        whitelist + min-events selection)
                          │
                          ▼
                    AnalysisResult
                    │            │
        reporting (CSV/JSON)   plotting (variation, frequency, cumulative POT)
```

## Design principles

- **One responsibility per module.** `flagging` knows nothing about pandas, ROOT,
  or databases; `aggregation` knows nothing about flagging; and so on. This keeps
  the statistical core trivially testable.
- **Configuration is the only detector-specific surface.** Variable lists, σ
  thresholds, voltage windows, whitelist criteria, column/branch names, and
  metadata-source coordinates all live in YAML validated by pydantic. Supporting
  a new detector or reconstruction source means writing a config, not code.
- **C++ only where it pays for itself.** The single C++ stage isolates the
  sbnanaobj StandardRecord dependency and the nested-vector reduction; the flat
  ntuple it emits is read everywhere else with uproot, so no downstream code
  needs a ROOT build.
- **Non-finite values are data, not crashes.** Ratios with zero denominators
  (e.g. hits-per-track in a track-less run) are emitted as NaN by extraction and
  dropped by the statistics layer, rather than special-cased throughout.

## Relationship to the ICARUS reference

The original ICARUS pipeline (`makeTTree_db_postgre.cc`,
`makeHists_db_postgre.cc`, `make_profiles_byStream.cc`) is reproduced as follows:

| ICARUS step | Here |
|-------------|------|
| `makeTTree` + per-event derivations in `makeHists` | `extraction/cpp/extract_caf.cc` |
| `TProfile` per-run mean | `aggregation.aggregate_per_run` |
| `isRunTagged` whitelist | `metadata.whitelist` (config-driven) |
| global mean ± 3σ, voltage windows, 100-event floor | `flagging` + `analysis.run_analysis` |
| σ-band PDF plots, flagged-run lists, cut POT | `plotting` + `reporting` |

The standard deviation uses `ddof=1` (divide by *n*−1), matching the original.
Per-run metadata joins, done in C++ against PostgreSQL in ICARUS, are Python here.
