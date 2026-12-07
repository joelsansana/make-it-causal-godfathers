# Provenance and scope

The Causal Godfathers team worked on the 2023 Make IT datathon in Coimbra. This repository reconstructs one preprocessing step independently in Python: group transactions by identifier and category, sum signed amounts, and fill missing category totals with zero.

## What the public repo contains

The CLI and tests are new code. The demo generates fictional transactions and labels in memory. It fits a nearest-centroid baseline on synthetic training IDs and reports macro-F1 on held-out synthetic IDs. That score is a demo result, not a result from the competition.

The original data, derived results, notebooks, predictions, and event materials are not part of this repository. The historical modeling and submission workflows were not reproduced. The demo is for illustrating the code, not for making decisions about real people.
