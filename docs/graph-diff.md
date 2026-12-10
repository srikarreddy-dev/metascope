# Graph comparison preview

Run `metascope diff candidate --baseline-project baseline --output changes.json` to compare two local Salesforce DX projects. Output is deterministic JSON with schema version 1, added and removed nodes, modified node metadata, added and removed edge triples, and coupling changes ranked by absolute change in unique direct consumers (ties by node key).

Node identity is the scanner key. Renames that change keys appear as removal plus addition; no rename inference is attempted. Evidence text and line changes alone are ignored in edge comparison. Multiple relationships between the same source and target count as one consumer. This is a static topology comparison, not a complete source diff, test execution, or deployment authorization. Exit 0 indicates a report was generated, not that the change is safe; exit 2 indicates an input or analysis error.

This public preview does not implement paid entitlements. Existing licensing is unchanged.
