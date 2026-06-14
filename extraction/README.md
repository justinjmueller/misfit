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
| `nreco` | SPINE reconstructed interactions (Pandora-slice analogue) |

These names match the `column:` entries in `configs/sbnd.yaml` and
`configs/icarus.yaml`.

## Building

Requires ROOT and sbnanaobj. In a UPS/spack environment:

```bash
setup root <version> -q <quals>
setup sbnanaobj <version> -q <quals>

cd extraction/cpp
cmake -B build -S .
cmake --build build -j
```

If sbnanaobj is not on the default paths, point the build at it:

```bash
cmake -B build -S . -DSBNANAOBJ_INC=/path/to/include -DSBNANAOBJ_LIB=/path/to/lib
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

## ⚠️ Validate branch names before production

CAF branch names change between productions. Confirm against the actual SBND
Spring-25 schema before trusting results, in particular:

- the SPINE interaction count (`rec.ndlp` / `rec.dlp`),
- the per-event POT location (`rec.hdr.pot`),
- `rec.slc.nuid.crlongtrkdiry` and `rec.slc.reco.pfp.trk.calo[plane].nhit`.

Each is flagged with a `NOTE` in `extract_caf.cc`.
