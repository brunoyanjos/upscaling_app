"""SSDI field-scale prediction page."""

import os

# The GUI performs scalar inference and does not require CUDA.
# Must be configured before importing JAX or modules that use JAX.
os.environ["JAX_PLATFORMS"] = "cpu"
