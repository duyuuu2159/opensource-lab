# Contributing

Kerfwise is a deterministic, offline planner. Please keep the CLI and renderer free
of network calls and runtime package dependencies. A small failing JSON fixture
is especially helpful for a solver issue. Use invented labels, not customer data.

1. Run the tests from the repository root with `PYTHONPATH=src` (PowerShell:
   `$env:PYTHONPATH="src"`), then `python -m unittest discover -s tests -v`.
2. A change to placement, pruning or tie-breaking needs a counterexample and
   agreement with the independent assignment oracle in `tests/test_solve.py`.
   Never turn an exhausted budget into an infeasibility or optimality proof.
3. Check English and Chinese sheets, including long labels, thin cuts and an
   actual print preview. For a deliberate diagram change, regenerate both
   SVGs in `docs/` from the matching gallery and 工坊 examples.
4. Test the wheel without a source path. CI also replays its bundles using a
   fresh portable build. Explain any change to serialized bytes in the PR.

Please use respectful language and describe how to reproduce the observed
behavior. Contributions are licensed under the repository's MIT license.
