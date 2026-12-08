# MetaScope v1.0.0

First stable release of the documented offline Salesforce DX dependency and impact analysis CLI. Includes Apex, Flow and LWC analysis, evidence-backed impact paths, ranked test candidates, baseline-aware comparison, JSON/Markdown/SARIF reports and deployment-readiness checklists.

Validated by GitHub Actions across Python 3.11–3.13 on Linux, including unit tests, synthetic oracle benchmarks and isolated wheel installation. The attached benchmark JSON contains measured results; SHA256SUMS.txt records artifact checksums.

Install the attached wheel with python -m pip install followed by its filename. See docs/user-guide.md and docs/demo.md in the tagged source.

Scope: AI-assisted portfolio software. Synthetic fixtures are not real-world accuracy evidence. No live Salesforce tests, deployment approval, independent security audit or full compiler semantics are claimed. Not published to PyPI.
