"""Consolidated run-level data-quality analysis for SBND and ICARUS.

The package implements the SBN data-quality methodology described in the
analysis note (following the ICARUS oscillation analysis, DocDB 42799): per-DAQ-run
means of reconstructed quantities are compared against a global mean and standard
deviation, and runs deviating beyond a threshold are flagged as bad.
"""

from __future__ import annotations

__version__ = "0.1.0"
