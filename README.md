# 2p_tissue_phantom

Scattering tissue phantoms for two-photon collection-path design.

This repository rebuilds the Monte Carlo model of
Zinter & Levene (2011), *Maximizing fluorescence collection efficiency in multiphoton
microscopy*, Opt. Express 19(16):15348, and validates it against the paper and against Zemax
OpticStudio (non-sequential mode). The model is then added to
[RayCrafter](https://github.com/raycrafter-optical-design/raycrafter), so that collection
paths can be scored with scattered light rather than ballistic light only.

In deep two-photon imaging most of the collected fluorescence has been scattered. It leaves the
objective's back aperture spread in position and angle, and a collection path that delivers
all of the ballistic light can lose much of the scattered light.

## What is here

Work is tracked as GitHub issues grouped into milestones (one per work package). A website with
the models and their validations will be published from this repository.

## Licence

MIT. See `LICENSE`.
