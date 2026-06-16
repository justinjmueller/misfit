// extract_caf.cc
//
// Stage 1 of the SBN data-quality pipeline: read a CAF file's `recTree`
// (caf::StandardRecord) and write a *flat* per-event ntuple
// ("data_validation_tree") containing only scalar branches. Every downstream
// stage is pure Python and reads this flat tree with uproot, so the nested
// StandardRecord vectors are touched only here.
//
// This is the only C++ in the project ("C++ as needed"). It ports the per-event
// derivations of the original ICARUS makeTTree_db_postgre.cc + makeHists_db_postgre.cc
// into a single, dependency-light reduction. Per-run aggregation, whitelisting,
// flagging, and plotting all happen in Python.
//
// Build: see ../README.md (needs ROOT, sbnanaobj >= v10_00_14, and srproxy).
//
// Accessor validation (verified against sbnanaobj v10_00_14 headers):
//   sr.hdr.{run,subrun,evt,pot}                    ✓  (pot is per-subrun; see POT note below)
//   sr.nslc / sr.slc                               ✓
//   slc.reco.{npfp,pfp}                            ✓  (SRSliceRecoBranch has pfp + npfp)
//   slc.is_clear_cosmic                            ✓
//   slc.nuid.crlongtrkdiry                         ✓  (SRNuID member)
//   pfp.trk.{len,calo[3]}                          ✓  (calo is SRTrackCalo[3], fixed C-array)
//   sr.opflashes / flash.totalpe                   ✓  (SROpFlash member)
//   sr.ndlp / sr.dlp                               ✓  (SRInteractionDLP vector)
//   dlp.{num_particles,num_primary_particles,size}  ✓  (size = voxel count, not particles)
//   dlp.particles / particle.{pid_scores[6],       ✓  (pid_scores has 6 categories;
//     primary_scores[2],size}                          primary_scores has 2; size = voxels)
//
// Input format: accepts both nested CAFs (recTree has one branch "rec" holding
// a full caf::StandardRecord) and flat CAFs (recTree has ~thousands of leaf
// branches, no "rec" branch). Format is auto-detected per file via
// caf::GetCAFType(); the flat path reads through caf::SRSpillProxy
// (= caf::Proxy<caf::StandardRecord>), which exposes the same field names as
// StandardRecord, so reduce() below is templated and shared by both paths.

#include <iostream>
#include <limits>
#include <string>
#include <vector>

#include "TFile.h"
#include "TTree.h"
#include "TTreeReader.h"
#include "TTreeReaderValue.h"

#include "sbnanaobj/StandardRecord/StandardRecord.h"
#include "sbnanaobj/StandardRecord/Proxy/SRProxy.h"

namespace {

// Per-event quantities written to the flat tree. Names match the `column`
// entries in configs/{sbnd,icarus}.yaml.
struct EventMetrics {
  unsigned int run = 0;
  unsigned int subrun = 0;
  unsigned int event = 0;
  float POT = 0.f;
  int nslc = 0;
  int npfp_total = 0;
  int n_clear_cosmic = 0;
  int n_beam_candidate = 0;
  double n_trk_hits_plane0 = 0.0;
  double n_trk_hits_plane1 = 0.0;
  double n_trk_hits_plane2 = 0.0;
  double n_hit_per_trk_plane0 = 0.0;
  double n_hit_per_trk_plane1 = 0.0;
  double n_hit_per_trk_plane2 = 0.0;
  double flash_pe_mean = 0.0;
  int nreco = 0;  // SPINE reconstructed interactions (Pandora-slice analogue)
  // --- DLP/SPINE detailed quantities ---
  // Counts: summed across interactions within the event.
  int dlp_n_particles = 0;
  int dlp_n_primary_particles = 0;
  // Means: averaged per interaction / per particle; NaN when denominator is 0.
  double dlp_interaction_size_mean = 0.0;  // mean voxels per DLP interaction
  double dlp_pid_score_mean_0 = 0.0;       // pid_scores[0]: photon
  double dlp_pid_score_mean_1 = 0.0;       // pid_scores[1]: electron
  double dlp_pid_score_mean_2 = 0.0;       // pid_scores[2]: muon
  double dlp_pid_score_mean_3 = 0.0;       // pid_scores[3]: pion
  double dlp_pid_score_mean_4 = 0.0;       // pid_scores[4]: proton
  double dlp_primary_score_mean_0 = 0.0;   // primary_scores[0]: not-primary
  double dlp_primary_score_mean_1 = 0.0;   // primary_scores[1]: primary
  double dlp_particle_size_mean = 0.0;     // mean voxels per DLP particle
};

// Beam-candidate definition from the analysis note: a non-clear-cosmic slice
// whose longest track is close to horizontal (|crlongtrkdiry| small).
constexpr float kBeamCandidateDirYCut = 0.1f;

// Reduce one StandardRecord (nested or, via caf::SRSpillProxy, flat) into the
// flat per-event metrics. Both record types expose identical field names, so
// the same body compiles against either.
template <typename Rec>
EventMetrics reduce(const Rec& sr) {
  EventMetrics m;
  m.run = sr.hdr.run;
  m.subrun = sr.hdr.subrun;
  m.event = sr.hdr.evt;
  m.POT = static_cast<float>(sr.hdr.pot);  // 0 in samples without spill POT
  m.nslc = sr.nslc;

  long total_track_hits[3] = {0, 0, 0};
  long n_tracks = 0;

  for (const auto& slc : sr.slc) {
    m.npfp_total += static_cast<int>(slc.reco.npfp);
    if (slc.is_clear_cosmic) {
      ++m.n_clear_cosmic;
    } else if (std::abs(slc.nuid.crlongtrkdiry) < kBeamCandidateDirYCut) {
      ++m.n_beam_candidate;
    }
    for (const auto& pfp : slc.reco.pfp) {
      const bool track_like = pfp.trk.len > 0;
      if (!track_like) continue;
      ++n_tracks;
      // calo is SRTrackCalo calo[3] — a fixed C-array, always three planes.
      total_track_hits[0] += pfp.trk.calo[0].nhit;
      total_track_hits[1] += pfp.trk.calo[1].nhit;
      total_track_hits[2] += pfp.trk.calo[2].nhit;
    }
  }

  m.n_trk_hits_plane0 = static_cast<double>(total_track_hits[0]);
  m.n_trk_hits_plane1 = static_cast<double>(total_track_hits[1]);
  m.n_trk_hits_plane2 = static_cast<double>(total_track_hits[2]);
  const double nan = std::numeric_limits<double>::quiet_NaN();
  if (n_tracks > 0) {
    m.n_hit_per_trk_plane0 = m.n_trk_hits_plane0 / n_tracks;
    m.n_hit_per_trk_plane1 = m.n_trk_hits_plane1 / n_tracks;
    m.n_hit_per_trk_plane2 = m.n_trk_hits_plane2 / n_tracks;
  } else {
    // No tracks: leave the ratio undefined; Python aggregation drops NaN.
    m.n_hit_per_trk_plane0 = nan;
    m.n_hit_per_trk_plane1 = nan;
    m.n_hit_per_trk_plane2 = nan;
  }

  double flash_pe_sum = 0.0;
  for (const auto& flash : sr.opflashes) flash_pe_sum += flash.totalpe;
  m.flash_pe_mean =
      sr.opflashes.empty() ? nan : flash_pe_sum / static_cast<double>(sr.opflashes.size());

  // SPINE reconstructed interaction multiplicity (Pandora-slice analogue).
  m.nreco = static_cast<int>(sr.ndlp);

  // --- DLP/SPINE detailed quantities ---
  int64_t dlp_n_particles = 0;
  int64_t dlp_n_primary_particles = 0;
  int64_t dlp_interaction_size_sum = 0;
  double  dlp_pid_sum[5] = {};
  double  dlp_primary_sum[2] = {};
  int64_t dlp_particle_size_sum = 0;
  int64_t n_dlp_particles = 0;

  for (const auto& interaction : sr.dlp) {
    dlp_n_particles         += interaction.num_particles;
    dlp_n_primary_particles += interaction.num_primary_particles;
    dlp_interaction_size_sum += interaction.size;
    for (const auto& particle : interaction.particles) {
      for (int k = 0; k < 5; ++k) dlp_pid_sum[k] += particle.pid_scores[k];
      dlp_primary_sum[0] += particle.primary_scores[0];
      dlp_primary_sum[1] += particle.primary_scores[1];
      dlp_particle_size_sum += particle.size;
      ++n_dlp_particles;
    }
  }

  m.dlp_n_particles         = static_cast<int>(dlp_n_particles);
  m.dlp_n_primary_particles = static_cast<int>(dlp_n_primary_particles);

  const int64_t n_dlp = static_cast<int64_t>(sr.dlp.size());
  m.dlp_interaction_size_mean =
      n_dlp > 0 ? static_cast<double>(dlp_interaction_size_sum) / n_dlp : nan;

  if (n_dlp_particles > 0) {
    const double np = static_cast<double>(n_dlp_particles);
    m.dlp_pid_score_mean_0   = dlp_pid_sum[0] / np;
    m.dlp_pid_score_mean_1   = dlp_pid_sum[1] / np;
    m.dlp_pid_score_mean_2   = dlp_pid_sum[2] / np;
    m.dlp_pid_score_mean_3   = dlp_pid_sum[3] / np;
    m.dlp_pid_score_mean_4   = dlp_pid_sum[4] / np;
    m.dlp_primary_score_mean_0 = dlp_primary_sum[0] / np;
    m.dlp_primary_score_mean_1 = dlp_primary_sum[1] / np;
    m.dlp_particle_size_mean = static_cast<double>(dlp_particle_size_sum) / np;
  } else {
    m.dlp_pid_score_mean_0   = nan;
    m.dlp_pid_score_mean_1   = nan;
    m.dlp_pid_score_mean_2   = nan;
    m.dlp_pid_score_mean_3   = nan;
    m.dlp_pid_score_mean_4   = nan;
    m.dlp_primary_score_mean_0 = nan;
    m.dlp_primary_score_mean_1 = nan;
    m.dlp_particle_size_mean = nan;
  }

  return m;
}

// Shared per-event bookkeeping for both the nested and flat read paths:
// applies the POT-dedup rule, stores into the branch-bound slot, and fills.
void record_event(EventMetrics computed, TTree& out_tree, EventMetrics& out_slot,
                   unsigned int& prev_run, unsigned int& prev_subrun) {
  // hdr.pot is the subrun-total POT — the same value for every event in a
  // subrun. Zero it out for all but the first event per (run, subrun) so
  // the Python aggregation (which sums this column) yields the correct total.
  const bool new_subrun = (computed.run != prev_run || computed.subrun != prev_subrun);
  if (!new_subrun) computed.POT = 0.f;
  prev_run = computed.run;
  prev_subrun = computed.subrun;
  out_slot = computed;
  out_tree.Fill();
}

int process_file(const std::string& in_path, TTree& out_tree, EventMetrics& m,
                 unsigned int& prev_run, unsigned int& prev_subrun) {
  std::unique_ptr<TFile> file(TFile::Open(in_path.c_str(), "READ"));
  if (!file || file->IsZombie()) {
    std::cerr << "ERROR: cannot open " << in_path << '\n';
    return 1;
  }
  auto* tree = static_cast<TTree*>(file->Get("recTree"));
  if (!tree) {
    std::cerr << "ERROR: no recTree in " << in_path << '\n';
    return 1;
  }

  if (caf::GetCAFType(tree) == caf::kFlat) {
    // The 2-arg ctor binds base/offset to caf::kDummyBase (0) / 0 — the
    // correct, constant subindex for a top-level record (each TTree row
    // holds exactly one StandardRecord, so there is no enclosing array to
    // index into). Do NOT pass a per-event counter as base: base+offset is a
    // subindex *within the current row's leaf data* (used internally for
    // nested vector/array elements), not a stand-in for the row number — the
    // row is selected entirely by LoadTree()/GetReadEntry() below. Binding a
    // growing per-event value as base caused increasingly out-of-bounds leaf
    // reads and a segfault on real production files.
    caf::SRSpillProxy proxy(tree, "rec");
    const long n_entries = tree->GetEntries();
    for (long i = 0; i < n_entries; ++i) {
      // LoadTree (not GetEntry!) — it only repositions the read cursor
      // (updates GetReadEntry(), which is all the proxy's cache-invalidation
      // check needs). GetEntry eagerly reads every active branch into ROOT's
      // own buffers, which collides with SRSpillProxy's own per-leaf
      // TBranch::GetEntry() calls on the same jagged-array branches.
      tree->LoadTree(i);
      record_event(reduce(proxy), out_tree, m, prev_run, prev_subrun);
    }
  } else {
    TTreeReader reader(tree);
    TTreeReaderValue<caf::StandardRecord> sr(reader, "rec");
    while (reader.Next()) {
      record_event(reduce(*sr), out_tree, m, prev_run, prev_subrun);
    }
  }
  return 0;
}

}  // namespace

int main(int argc, char** argv) {
  if (argc < 3) {
    std::cerr << "Usage: extract_caf <output.root> <input1.caf.root> [input2 ...]\n";
    return 2;
  }
  const std::string out_path = argv[1];

  std::unique_ptr<TFile> out_file(TFile::Open(out_path.c_str(), "RECREATE"));
  if (!out_file || out_file->IsZombie()) {
    std::cerr << "ERROR: cannot create " << out_path << '\n';
    return 1;
  }
  // ROOT owns TTree objects via gDirectory (the current open file). Do NOT
  // wrap in unique_ptr: Close() deletes it, and a second delete would segfault.
  TTree* out_tree = new TTree("data_validation_tree", "Flat per-event DQ tree");

  EventMetrics m;
  unsigned int prev_run = UINT_MAX, prev_subrun = UINT_MAX;
  out_tree->Branch("run", &m.run);
  out_tree->Branch("subrun", &m.subrun);
  out_tree->Branch("event", &m.event);
  out_tree->Branch("POT", &m.POT);
  out_tree->Branch("nslc", &m.nslc);
  out_tree->Branch("npfp_total", &m.npfp_total);
  out_tree->Branch("n_clear_cosmic", &m.n_clear_cosmic);
  out_tree->Branch("n_beam_candidate", &m.n_beam_candidate);
  out_tree->Branch("n_trk_hits_plane0", &m.n_trk_hits_plane0);
  out_tree->Branch("n_trk_hits_plane1", &m.n_trk_hits_plane1);
  out_tree->Branch("n_trk_hits_plane2", &m.n_trk_hits_plane2);
  out_tree->Branch("n_hit_per_trk_plane0", &m.n_hit_per_trk_plane0);
  out_tree->Branch("n_hit_per_trk_plane1", &m.n_hit_per_trk_plane1);
  out_tree->Branch("n_hit_per_trk_plane2", &m.n_hit_per_trk_plane2);
  out_tree->Branch("flash_pe_mean", &m.flash_pe_mean);
  out_tree->Branch("nreco", &m.nreco);
  out_tree->Branch("dlp_n_particles", &m.dlp_n_particles);
  out_tree->Branch("dlp_n_primary_particles", &m.dlp_n_primary_particles);
  out_tree->Branch("dlp_interaction_size_mean", &m.dlp_interaction_size_mean);
  out_tree->Branch("dlp_pid_score_mean_0", &m.dlp_pid_score_mean_0);
  out_tree->Branch("dlp_pid_score_mean_1", &m.dlp_pid_score_mean_1);
  out_tree->Branch("dlp_pid_score_mean_2", &m.dlp_pid_score_mean_2);
  out_tree->Branch("dlp_pid_score_mean_3", &m.dlp_pid_score_mean_3);
  out_tree->Branch("dlp_pid_score_mean_4", &m.dlp_pid_score_mean_4);
  out_tree->Branch("dlp_primary_score_mean_0", &m.dlp_primary_score_mean_0);
  out_tree->Branch("dlp_primary_score_mean_1", &m.dlp_primary_score_mean_1);
  out_tree->Branch("dlp_particle_size_mean", &m.dlp_particle_size_mean);

  int status = 0;
  for (int i = 2; i < argc; ++i) {
    std::cout << "Processing " << argv[i] << '\n';
    status |= process_file(argv[i], *out_tree, m, prev_run, prev_subrun);
  }

  out_file->Write();
  out_file->Close();
  std::cout << "Wrote " << out_path << '\n';
  return status;
}
