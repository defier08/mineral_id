"""Mineral-ID: multimodal mineral/rock identification system.

Four-channel architecture:
  1. Vision (SigLIP 2 + DINOv2 + Xception)
  2. Rule engine (physical properties matching)
  3. Spectral (Raman + VNIR-SWIR + thermal emission)
  4. GNN (geochemical features -> rock type)
"""
