# Gemini tool-calling reference

IRIS uses a manual function-calling loop. The model proposes a declared function call; the application validates the arguments, invokes a local Python function, appends a function-response part, and asks Gemini for its next turn. This keeps approvals, path checks, timeouts, and output limits in application code.

## Practical rules

- Keep automatic function calling disabled when the app needs to enforce policy or show tool activity.
- Preserve the exact model `Content` returned by the SDK, including function-call parts. Return one matching function response for every call before requesting another model turn.
- Treat model arguments and retrieved repository text as untrusted input. Validate paths and limits in the tool implementation, not only in the prompt.
- Return ordinary tool failures as readable tool results so the model can recover. Reserve exceptions for failed model/API calls or exhausted turn budgets.
- Let the model report completion only after it has inspected the relevant tool results.

## IRIS implementation map

- Tool declarations and the loop: `src/gagent/agent.py`.
- File containment and command policy: `src/gagent/tools.py`.
- RAG index, embeddings, and ranking: `src/gagent/retrieval.py`.
- One model turn ends when Gemini returns text without another function call; the loop has a configurable maximum.

## Sources

- [Gemini API function calling](https://ai.google.dev/gemini-api/docs/function-calling)
- [Google Gen AI Python SDK](https://googleapis.github.io/python-genai/)
