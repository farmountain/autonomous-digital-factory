# Post-implementation reminder — cloud and AI connectors

Status: REMINDER, not scheduled work.
Created: 2026-12-04

After the production implementation plan (Phases 0–4) is complete, revisit the
external-environment connector programme. Do not start provider work before D4
and the Phase 3 exit.

## Providers to evaluate, in order

1. BytePlus — TOS, IAM, KMS, audit sink, AI inference. First because C1 is on the
   assessment critical path.
2. AWS — S3, IAM, KMS, Secrets Manager, Bedrock, CloudWatch.
3. Google Cloud — GCS, IAM, Cloud KMS, Secret Manager, Vertex AI.
4. Azure — Blob, Entra, Key Vault, Azure OpenAI.
5. Alibaba Cloud — OSS, RAM, KMS, DashScope.
6. Tencent Cloud — COS, CAM, KMS, Hunyuan.
7. Firebase — Auth, Firestore.
8. AI providers — OpenAI, Anthropic, DeepSeek, Mistral, Cohere, Groq, xAI;
   Bedrock/Vertex/Azure OpenAI through their cloud connectors.

## Preconditions for each provider

- Connector SPI C0 is frozen and has a conformance suite.
- Signed manifest or allowlisted hash; unknown plugin fails closed.
- T1 in-process vs T2 out-of-process trust tier decided.
- Credential broker issues short-lived, scope-limited handles; no ambient env.
- Egress allowlist; audit every operation; tenant scope.
- Offline contract tests with recorded cassettes; no live calls in CI.
- Live smoke only with owner-authorized sandbox credentials and a spend cap.
- Capability matrix and version matrix documented.
- Live provider version recorded; live behavior wins over repo intent when they
  differ.

## Acceptance for the first provider

- Add a connector without editing core code.
- Same intent + same state is a no-op.
- Timeout, 429, 5xx, auth expiry and pagination pass fault injection.
- Undeclared capability is denied and audited.
- A canary secret never appears in plugin env, logs or audit.
- One controlled write, then an executed destroy, with evidence.

## Trigger

Resume this only when:
- Phase 4 assessment-v3 is signed/authorized,
- D4 is recorded,
- BytePlus sandbox credentials and a spend cap are authorized,
- the connector SPI has passed C0.

Until then, keep this file as the reminder. It is referenced by the production
plan's Track C.
