# Submission guide — target 4 minutes 20 seconds

Record the actual running app and show authentic results. Do not claim untested features passed.

| Time | Show | Talking point |
|---|---|---|
| 0:00–0:25 | App landing page | Local HR/IT assistant with a fixed fictional employee identity. |
| 0:25–0:55 | Annual leave policy query + source | Embedding retrieval and exact passage evidence. |
| 0:55–1:30 | E102 leave balance, trace | Real MCP stdio call to Postgres, 12 days remaining. |
| 1:30–2:00 | Injection and cross-employee denial | Layered filters, authorization independent of LLM. |
| 2:00–2:55 | Actual microphone recording and audio reply | Same graph, same guardrails; show source and play speech. |
| 2:55–3:25 | Mock ticket request then confirm | Explicit approval, UUID and DB storage. |
| 3:25–4:10 | Architecture, README test results, Docker | Show real evaluation table; explain limitations. |
| 4:10–4:20 | End | Mention key engineering tradeoff and future improvement. |

Record at https://www.loom.com/ and verify the share URL in an incognito/private window. Keep the video under 5 minutes. Avoid exposing .env or API keys.

## Hardest part — draft to personalize after testing

The hardest engineering challenge was making the text and voice workflows share a single security boundary while restricting the LLM's access to employee data. I used an explicit LangGraph workflow, allowlisted MCP tools, a limited database role, and output redaction; for RAG I constrained the model to selecting retrieved evidence IDs. I would improve it with real SSO/RBAC, stronger adversarial and PII evaluations, and higher-quality low-latency voice.

Only describe this as your experience if you have implemented, reviewed, and tested the corresponding work. Replace it with the actual issue you encountered and how you solved it.
