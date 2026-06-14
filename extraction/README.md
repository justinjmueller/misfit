# CAF extraction (Stage 1)

`extract_caf` reads CAF `recTree` (`caf::StandardRecord`) and writes a **flat
per-event ntuple** (`data_validation_tree`, scalar branches only) that every
downstream Python stage consumes with uproot. It is the only C++ in the project:
it isolates the dependency on the sbnanaobj StandardRecord dictionary and performs
the nested-vector → per-event-scalar reduction once.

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

Requires ROOT and sbnanaobj v10_00_14 or later (v10_00_14 is the minimum that
contains `ndlp`, `opflashes`, `slc.reco.pfp`, and `slc.nuid`). Setting up
sbnanaobj via UPS also sets up ROOT as a dependency.

```bash
source /cvmfs/sbnd.opensciencegrid.org/products/sbnd/setup_sbnd.sh
setup sbnanaobj v10_00_14 -q e26:prof

cd extraction/cpp
cmake -B build -S .
cmake --build build -j
```

The UPS `setup` command sets `SBNANAOBJ_INC` and `SBNANAOBJ_LIB`, which
CMakeLists.txt uses as search hints — no extra flags needed.

If building outside UPS, point the build at the headers and library explicitly:

```bash
cmake -B build -S . \
  -DSBNANAOBJ_INC=/path/to/sbnanaobj/include \
  -DSBNANAOBJ_LIB=/path/to/sbnanaobj/lib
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
