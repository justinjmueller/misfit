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
// Build: see ../README.md (needs ROOT and sbnanaobj's StandardRecord dictionary).
//
// NOTE: CAF branch names evolve between productions. The accessors below target
// the common StandardRecord layout; validate them against the schema of the
// SBND Spring-25 CAFs before production use (in particular the SPINE branch
// `ndlp`/`dlp` and the per-event POT location).

#include <iostream>
#include <limits>
#include <string>
#include <vector>

#include "TFile.h"
#include "TTree.h"
#include "TTreeReader.h"
#include "TTreeReaderValue.h"

#include "sbnanaobj/StandardRecord/StandardRecord.h"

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
};

// Beam-candidate definition from the analysis note: a non-clear-cosmic slice
// whose longest track is close to horizontal (|crlongtrkdiry| small).
constexpr float kBeamCandidateDirYCut = 0.1f;

// Reduce one StandardRecord into the flat per-event metrics.
EventMetrics reduce(const caf::StandardRecord& sr) {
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
      if (pfp.trk.calo.size() > 0) total_track_hits[0] += pfp.trk.calo[0].nhit;
      if (pfp.trk.calo.size() > 1) total_track_hits[1] += pfp.trk.calo[1].nhit;
      if (pfp.trk.calo.size() > 2) total_track_hits[2] += pfp.trk.calo[2].nhit;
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

  return m;
}

int process_file(const std::string& in_path, TTree& out_tree, EventMetrics& m) {
  std::unique_ptr<TFile> file(TFile::Open(in_path.c_str(), "READ"));
  if (!file || file->IsZombie()) {
    std::cerr << "ERROR: cannot open " << in_path << '\n';
    return 1;
  }
  TTreeReader reader("recTree", file.get());
  TTreeReaderValue<caf::StandardRecord> sr(reader, "rec");
  while (reader.Next()) {
    m = reduce(*sr);
    out_tree.Fill();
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
  auto out_tree = std::make_unique<TTree>("data_validation_tree", "Flat per-event DQ tree");

  EventMetrics m;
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

  int status = 0;
  for (int i = 2; i < argc; ++i) {
    std::cout << "Processing " << argv[i] << '\n';
    status |= process_file(argv[i], *out_tree, m);
  }

  out_file->Write();
  out_file->Close();
  std::cout << "Wrote " << out_path << '\n';
  return status;
}
