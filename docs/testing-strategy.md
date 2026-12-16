# Verification strategy

See [testing](testing.md) for reproducible commands and measured results.

| Gate | Evidence |
| --- | --- |
| Data | Test access on a dedicated database through the restricted role. |
| Decisions | Exercise new complaints, duplicates, an unrelated symptom on the same feature, unavailable developers and recurrence after verification. |
| Side effects | Simulate a lost response, reconcile by marker and verify the remote ID on repeat approval. |
| Memory | Check source IDs, off mode, client separation, retries and verified-only reuse. |
| UI | Test desktop workflow and narrow-screen navigation. Inspect the build, console, error states and provider status. |
| Hosted release | Verify OAuth, membership, redirects, origin, health and sign-out before sharing a hosted URL. |

Report provider checks, test transports and deployed checks separately.
