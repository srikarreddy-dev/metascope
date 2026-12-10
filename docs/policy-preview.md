# Local CI policy preview

Experimental feature; no paid entitlement or deployment authorization is implemented.

Create a JSON policy file:

```json
{"max_risk":"moderate","max_dependents":50,"require_tests":true}
```

Run `metascope impact PROJECT --changed PATH --policy policy.json`. The policy option emits JSON instead of the normal report format. Exit 0 means the static policy passed; 3 means a violation; 2 means an input or analysis error. Unknown paths fail closed. Recommended tests are not executed tests. The unique dependent count combines direct and transitive dependents. Risk thresholds are low, moderate, high and critical. Defaults are as shown above. Unknown policy keys and incorrect types are rejected.

This is a local preview of configurable CI gating. It does not authorize Salesforce deployment or replace live validation. Commercial packaging, licensing, team policy distribution and audit controls remain future work.
