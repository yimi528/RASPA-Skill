# Changelog

## v0.1.0 — 2026-12-24

First public release of RASPA-Skill for auditing, running and reviewing RASPA3 adsorption studies.

### Included

- Check charged P1 structures, rigid guest geometry, force-field coverage, feed composition and supercell dimensions.
- Plan GCMC pressure series and Widom insertions, snapshot inputs, run locally or generate a Slurm worker array.
- Monitor an existing allocation over SSH without submitting jobs. A separate command previews a new submission and requires explicit confirmation.
- Compare reported conditions with the inputs, check block statistics and compare independent repeats.
- Provide offline examples, English and Chinese instructions, and an advisory PR review in GitHub Actions. Maintainers retain all review and merge decisions.

### Validation and limitations

- The supported engine output format is RASPA 3.0.18. The local smoke test uses synthetic data. A short run may legitimately require review.
- Read-only monitoring has been exercised on a live Slurm batch. Submission and fault handling were tested with a simulated scheduler. The release does not establish scientific convergence or benchmark cluster performance.
- Existing runs should use their bundled scripts. Start a fresh run directory to apply a newer workflow.
