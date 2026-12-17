# Secure MCP Server development instructions

Keep the project independent of ThreatLens. Default to local synthetic fixtures, deny unknown actions, and enforce permissions outside the model. Never add real credentials, production logs, arbitrary shell/filesystem tools, or remote listeners without explicit design review. Do not expose approval issuance as a model-callable tool. Document actual versus proposed controls and only claim test results from executed tests. Run policy and transport tests after changes; record dependency versions, failures, and residual risk.
