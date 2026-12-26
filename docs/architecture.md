# Architecture and engineering decisions

```mermaid
flowchart TD
    UI[Streamlit text] --> G[Input security]
    MIC[Microphone] --> STT[Gemini audio transcription] --> G
    G -->|Blocked| O[Output validation and redaction]
    G -->|Allowed| R[LangGraph model intent classifier]
    R -->|Policy| V[Chroma vector retrieval]
    V --> E[LLM selects evidence IDs]
    E --> X[Exact approved passage + citations]
    X --> O
    R -->|Employee| M[Private stdio MCP client]
    R -->|Ticket| C[Explicit UI confirmation]
    C -->|Confirmed| M
    C -->|Not confirmed| O
    M --> S[FastMCP server]
    S --> DB[(PostgreSQL restricted role)]
    S --> O
    R -->|Out of scope / unsafe| O
    O --> TXT[Validated text]
    O --> TTS[Local eSpeak NG] --> AUDIO[Audio player]
```

## Threat model

- Treat user prompts, transcribed input and retrieved policy passages as untrusted. Normalize Unicode and remove format controls, block common injection patterns and sensitive-data requests, then classify with structured outputs. A model classification is not an authorization decision.
- The model cannot supply SQL, identity or arbitrary tool arguments. Employee identity is fixed in both trusted client and server. The MCP child is private stdio, not exposed as a network service. A database login with limited column grants handles actual tool calls; the owner is not used by the app.
- The model selects retrieved passage IDs, not free-form answer prose. Code only accepts IDs actually retrieved and returns approved exact text with citations. This prevents fabricated facts in generated prose but cannot guarantee that the selected passage is relevant.
- Detect common direct/indirect injection patterns; reject suspicious policy sections during ingestion. Only curated synthetic policies are included. This is not a complete adversarial defense or arbitrary-document ingestion product.
- Redact recognized email, phone, government ID and credential patterns before LLM calls, ticket persistence and display/speech. Regex coverage is incomplete (e.g. names, addresses, nonstandard formats). Audio necessarily reaches the STT vendor before text redaction. No raw audio logging.
- Ticket creation uses a UI confirmation and app-generated UUID. It is idempotent for the same UUID. The MCP subprocess trusts the local app to confirm; it does not independently authenticate a remote human.
- No public deployment or real employee information. Production needs SSO, per-user authorization enforced at the database layer, secure secrets, policy ingestion approval, stronger PII detection, observability, rate limits, audit logs, and larger adversarial/grounding evaluations.

## Scope and tradeoffs

- One-turn requests, not multi-turn conversational memory; chat history is only presentation state.
- One synthetic identity E102. Other IDs are denied; no name or identity lookup.
- Local TTS intentionally prioritizes reproducibility and exact sanitized text over naturalness. No paid TTS fallback. No realtime streaming.
- A private MCP stdio process is spawned per tool call for simplicity. A persistent authenticated MCP service and connection pooling would improve performance.
- Policy sections are small and pre-chunked. Chroma index is fingerprinted by content and embedding model, and created on first policy request. Old index versions persist until volume cleanup.
- Gemini 3.5 Flash-Lite performs routing, evidence selection and audio transcription. Gemini Embedding produces vectors. Free-tier access must be verified on the reviewer’s account. Use only synthetic data.

## v2 additions

The execution inspector records actual per-node and total graph wall time with bounded, non-sensitive metadata. It does not expose model prompts, raw tool payloads or private reasoning. Failed requests retain a safe error result, not partial sensitive state. STT and TTS latency are outside the measured graph interval.

The ticket dashboard reads the latest 50 records via the authorized `list_tickets` MCP tool. A security-barrier view filters to E102, and the application role receives SELECT on that view only (its existing ticket ID permission for conflict handling is preserved). The UI validates UUIDs, status and timestamps and redacts displayed issue content. The migration is additive and must be run on existing volumes.

Policy ingestion and final selected evidence now run injection checks on normalized text. This blocks tested obfuscations, not all attacks. Piper neural TTS is an optional local CPU build; runtime failures fall back to eSpeak, with the actual engine identified in the UI. The same sanitized graph output is used for both engines.
