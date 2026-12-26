"""Lantern Durham: forecasts places, never people."""
import os

# The training sets are small, so extra threads cost more than they save.
os.environ.setdefault("OMP_NUM_THREADS", "1")
