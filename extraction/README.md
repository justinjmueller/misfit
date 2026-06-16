# CAF extraction (Stage 1)

`extract_caf` reads CAF `recTree` (`caf::StandardRecord`) and writes a **flat
per-event ntuple** (`data_validation_tree`, scalar branches only) that every
downstream Python stage consumes with uproot. It is the only C++ in the project:
it isolates the dependency on the sbnanaobj StandardRecord dictionary and performs
the nested-vector → per-event-scalar reduction once.

## Supported input formats

Both CAF flavors are accepted, autodetected per file — no flag needed:

- **Nested CAF** (`*.caf.root`): `recTree` has one branch `rec` holding a full
  `caf::StandardRecord` object. Read via `TTreeReader`/`TTreeReaderValue`.
- **Flat CAF** (`*.flat.caf.root`): `recTree` has no `rec` branch, instead
  thousands of individual leaf branches (`rec.hdr.run`, `rec.slc.reco.pfp.trk.calo[0].nhit`,
  ...). Read via `caf::SRSpillProxy` (`caf::Proxy<caf::StandardRecord>`), which
  exposes the same field names as `StandardRecord`, so the per-event reduction
  logic (`reduce()`) is written once and templated over both record types.

Detection uses `caf::GetCAFType(tree)` (from the `srproxy` package), the same
mechanism the proxy classes use internally, rather than a manual branch-name
check.

## Output branches

| Branch | Meaning |
|--------|---------|
| `run`, `subrun`, `event` | event identifiers |
| `POT` | per-event POT (0 when the sample carries no spill POT) |
| `nslc` | number of Pandora slices |
| `npfp_total` | total PFPs across slices |
| `n_clear_cosmic` | Pandora clear-cosmic slices |
| `n_beam_candidate` | non-clear-cosmic slices with near-horizontal longest track |
| `n_trk_hits_plane{0,1,2}` | tracked hits per plane |
| `n_hit_per_trk_plane{0,1,2}` | tracked hits per track per plane (NaN if no tracks) |
| `flash_pe_mean` | mean optical-flash PE (NaN if no flashes) |
| `nreco` | SPINE reconstructed interactions (`rec.ndlp`) |
| `dlp_n_particles` | total DLP particles across all interactions |
| `dlp_n_primary_particles` | total DLP primary particles across all interactions |
| `dlp_interaction_size_mean` | mean voxels per DLP interaction (NaN if no interactions) |
| `dlp_pid_score_mean_{0..4}` | mean PID softmax score across all DLP particles: photon/e/µ/π/p (NaN if no particles) |
| `dlp_primary_score_mean_{0,1}` | mean primary softmax score across all DLP particles: not-primary / primary (NaN if no particles) |
| `dlp_particle_size_mean` | mean voxels per DLP particle (NaN if no particles) |

These names match the `column:` entries in `configs/sbnd.yaml` and
`configs/icarus.yaml`.

## Building

Requires ROOT, sbnanaobj v10_00_14 or later (v10_00_14 is the minimum that
contains `ndlp`, `opflashes`, `slc.reco.pfp`, and `slc.nuid`), and `srproxy`
(provides the flat-CAF read path; sbnanaobj's UPS table declares it as a
required dependency — `setupRequired(srproxy v00.44 ...)` — so it should be
set up automatically by `setup sbnanaobj`; confirm with `printenv | grep
SRPROXY` after that command, and only add an explicit `setup srproxy ...` if
it's missing). Setting up sbnanaobj via UPS also sets up ROOT as a dependency.

```bash
source /cvmfs/sbnd.opensciencegrid.org/products/sbnd/setup_sbnd.sh
setup sbnanaobj v10_00_14 -q e26:prof
setup gcc v12_1_0

cd extraction/cpp
cmake -B build -S .
cmake --build build -j
```

The UPS `setup` command sets `SBNANAOBJ_INC`, `SBNANAOBJ_LIB`, and (via the
`srproxy` dependency) `SRPROXY_INC`, which CMakeLists.txt uses as search hints
— no extra flags needed.

**The `setup gcc v12_1_0` step is required and easy to miss** — `setup
sbnanaobj`/`setup root` do NOT put a matching compiler on `PATH` (`e26` is the
qualifier denoting "built with GCC 12.1.0," confirmed via `strings
libCore.so | grep GCC:`, but it's not a `setupRequired` dependency of the
product itself). Without it, `cmake` silently picks up whatever `g++` is
already on `PATH`, producing a binary linked against a different glibc/libstdc++
ABI than ROOT/sbnanaobj — symptom: `version 'GLIBC_2.3x' not found` at
runtime, even though the build itself succeeds. `gcc` has no UPS qualifiers
of its own (`setup gcc v12_1_0`, no `-q`). If you've already configured once
without it, `rm -rf build` before retrying — the wrong compiler is cached in
`CMakeCache.txt`.

If building outside UPS, point the build at the headers and libraries explicitly:

```bash
cmake -B build -S . \
  -DSBNANAOBJ_INC=/path/to/sbnanaobj/include \
  -DSBNANAOBJ_LIB=/path/to/sbnanaobj/lib \
  -DSRPROXY_INC=/path/to/srproxy/include
```

## Running

```bash
./build/extract_caf out.root input1.caf.root [input2.caf.root ...]
```

or from Python:

```python
from sbn_data_quality.extraction import run_extraction
run_extraction("extraction/cpp/build/extract_caf", "out.root", ["input.caf.root"])
```

## Schema validation status

All accessors were verified against the `sbnanaobj v10_00_14` headers (the
minimum version required; Spring-25 MCP2025B_02 used `sbncode v10_06_00_02`
which embeds a compatible version):

| Accessor | Status |
|----------|--------|
| `rec.hdr.{run,subrun,evt}` | ✓ confirmed |
| `rec.hdr.pot` | ✓ confirmed — **per-subrun value**, not per-event; extractor zeros it for subsequent events in each subrun so Python `.sum()` is correct |
| `rec.nslc` / `rec.slc` | ✓ confirmed |
| `rec.slc.reco.npfp` / `.pfp` | ✓ confirmed (`SRSliceRecoBranch` has `pfp` + `npfp` in v10+) |
| `rec.slc.is_clear_cosmic` | ✓ confirmed |
| `rec.slc.nuid.crlongtrkdiry` | ✓ confirmed (`SRNuID` member) |
| `rec.slc.reco.pfp.trk.len` | ✓ confirmed |
| `rec.slc.reco.pfp.trk.calo[0/1/2].nhit` | ✓ confirmed — `calo` is `SRTrackCalo calo[3]`, a fixed C-array |
| `rec.opflashes` / `.totalpe` | ✓ confirmed (`SROpFlash` member) |
| `rec.ndlp` | ✓ confirmed (SPINE interaction count) |

Still to verify at runtime against an actual Spring-25 CAF: that the TTreeReader
correctly deserializes all nested vectors via the StandardRecord dictionary.

### Flat-CAF path

| Check | Status |
|-------|--------|
| Every proxy field path used by `reduce()` exists on `caf::Proxy<caf::StandardRecord>` | ✓ confirmed against `sbnanaobj v10_00_14` Proxy headers (`hdr`, `slc`, `slc.reco.{npfp,pfp}`, `slc.is_clear_cosmic`, `slc.nuid.crlongtrkdiry`, `pfp.trk.{len,calo[3]}`, `opflashes.totalpe`, `ndlp`/`dlp`, `dlp.{num_particles,num_primary_particles,size,particles}`, `particle.{pid_scores[6],primary_scores[2],size}`) |
| `Proxy<vector<T>>` supports range-for | ✓ confirmed (`begin()`/`end()` in `BasicTypesProxy.h`) |
| `Proxy<T[N]>` supports `operator[]` | ✓ confirmed |
| Entry-advance idiom: construct with the 2-arg ctor (`caf::SRSpillProxy proxy(tree, "rec");`), call `tree->LoadTree(i)` per iteration, reuse the same `proxy` for every entry | ✓ confirmed correct by reading `Proxy<T>::GetValueFlat()` directly (`BasicTypesProxy.cxx`): the TTree row is selected entirely via `fTree->GetReadEntry()` (set by `LoadTree`); `base`/`offset` are a *subindex within the current row's leaf data* (`GetTypedValueWrapper(fLeaf, fVal, fBase+fOffset)`), used internally for nested vector/array element addressing. For a top-level record (one per row, no enclosing array) the correct subindex is the constant `caf::kDummyBase` (0) — **not** a per-event counter. Two earlier, incorrect attempts: (1) `tree->GetEntry(i)` instead of `LoadTree(i)` — eagerly reads every active branch into ROOT's own buffers, colliding with the proxy's own per-leaf reads; (2) binding a growing per-event variable as `base` — silently requests out-of-bounds leaf subindices that grow every iteration. Both caused segfaults on real ICARUS production data; root-caused by reading the proxy source directly rather than guessing from header declarations alone. |
| Runtime read against a real flat CAF | pending re-test with the corrected idiom above |
