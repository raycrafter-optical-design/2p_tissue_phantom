"""Zemax OpticStudio scripts for the scattering validation (run by a person on the Zemax PC).

``z0_capability_check.py`` (issue #31), ``z1_sample_monte_carlo.py`` (issue #32) and
``z2_sequential_trace.py`` (issue #33) are uv single-file scripts; the other modules here hold what they share and what the comparison reads.
Nothing in this package imports ZOSPy at import time, so everything but the scripts' Zemax steps
can be tested anywhere.
"""
