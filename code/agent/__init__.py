"""Agent layer — multi-channel fusion, rock inference, and report generation.

Channels:
  1. Vision   (SigLIP 2 + DINOv2 + Xception)
  2. Physical (rule engine — implemented)
  3. Spectral (Raman + VNIR-SWIR + thermal emission)
  4. GNN      (geochemical features -> rock type)
"""

from agent.types import (
    ChannelResult,
    FusionInput,
    FusionResult,
    IdentifyRequest,
    DEFAULT_CHANNEL_WEIGHTS,
    redistribute_weights,
)
from agent.fusion import FusionEngine, identify
