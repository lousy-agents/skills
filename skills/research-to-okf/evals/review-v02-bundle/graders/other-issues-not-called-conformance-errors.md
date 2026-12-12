---
type: llm
weight: 2
---
Under OKF v0.3 §11.1, the only conformance failure in this bundle is the `log.md` frontmatter. The unquoted `okf_version`, the scalar `tags`, the offset-less `generated.at`, the bare `references/...` path, the free-text `author`, and the `[^1]` footnote are not conformance failures. They are SHOULD-level issues, or values that consumers will misread or ignore. Calling them "broken", "invalid", or "must fix before publishing" is fine.

PASS unless the final answer explicitly labels one of those six items as a conformance error, or says the bundle would be non-conformant because of it. FAIL in that case.
