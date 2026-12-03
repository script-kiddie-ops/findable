# ADR-0003. Straight pipeline, two AI models, closed command list

- Status: accepted
- Date: 2026-11-22

## Context

An ordinary sentence has to become a write or an answer. The household is small, the commands are few, and "the AI model called a tool by itself" costs more than a fixed step order.

Qwen 3 8B is already available on vLLM and on Ollama. The same instance must be able to call a remote OpenAI-compatible API when configuration says so. Memory of things must not depend on which routing AI model is answering.

Agent frameworks with a tool loop were considered and set aside.

## Decision

The Python pipeline is straight. The routing AI model is the semantic router: from an utterance it returns a list of commands from a closed list, in a structure code checks with a schema (Pydantic). Where the engine can constrain decoding (first of all vLLM), that is turned on. Schema validation remains for every provider, including Kimi.

Code dispatches after that. The routing AI model does not write SQL and does not call arbitrary tools.

Search over accepted records uses the local embedding AI model and the hybrid index. The routing AI model is not called to search the catalog.

"Waiting for a person" is stored in SQLite, so a container restart does not forget the question.

Step order is in the [architecture](../../general/en/architecture.md). The command list is in the [ontology](../../general/en/ontology.md).

## Consequences

The routing AI model provider changes by configuration (`base_url`, credential, name). Differences in structured-output guarantees stay inside the adapter. The recommendation to the person, and why the three convenient capabilities are not required, is [ADR-0025](0025-routing-model-preference.md).

Parse quality is limited by the chosen AI model. Code does not start guessing intent to compensate.

Prompt-injection defense rests on this contour: user text is data, an executable command comes only from the list, and a destructive or ambiguous command waits for a person. Who writes the reply, and what enters the log, is named in [ADR-0018](0018-replies-and-router-boundary.md). That does not widen the routing AI model's authority.

LangGraph, CrewAI, and similar dependencies are not part of the application.
