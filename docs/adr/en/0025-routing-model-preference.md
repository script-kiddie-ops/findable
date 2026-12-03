# ADR-0025. Which routing AI model we prefer

- Status: accepted
- Date: 2026-11-23

## Context

[ADR-0003](0003-deterministic-pipeline.md) left the provider free: `base_url`, credential, and name. A hard schema is turned on where the engine can constrain decoding, first of all on vLLM. The reply is validated with Pydantic anyway, including for a provider such as Kimi. The [stack](../../general/en/stack.md) adds one retry on broken JSON, temperature 0, and Qwen thinking left off.

The person who installs the bot needs a short piece of advice on which AI models are more convenient in this role. The advice must not become a list without which the process refuses to start.

## Decision

The three capabilities are a recommendation to the person who chooses the routing AI model. Startup does not check them. The name in `routing_ai_model` stays a free string.

A preferred AI model has all three at once:

1. Structured Outputs: the engine returns JSON constrained to the Pydantic schema.
2. The request can turn reasoning off.
3. The request can set a temperature. The client sets 0.

When a capability is missing, the process does not fill the gap by guessing a command. The way around it is already accepted and stays as follows:

- Where the engine can constrain decoding, the adapter turns that on. Differences in the guarantee stay inside the adapter ([ADR-0003](0003-deterministic-pipeline.md)).
- Every reply is checked with Pydantic, even when the engine did not force the schema.
- Broken JSON is retried once.
- The client asks for temperature 0. An engine that ignores temperature is not rejected for that.
- For Qwen, the client asks to turn reasoning off. If it cannot be turned off, the reasoning text does not reach Telegram: only text assembled by code goes to the chat ([ADR-0018](0018-replies-and-router-boundary.md)). That same reply is still checked against the schema.
- Code does not insert a command to compensate for a weak parse.
- While the routing AI model is down, or its reply never passes the check, a new utterance is not parsed. Search over accepted records keeps working: it calls the local embedding AI model and the projections, not the router.

The reply catalog in [ADR-0021](0021-interface-language.md) has no row for a second broken JSON in a row. This decision does not add one.

Temperature and the reasoning switch are client behavior, not fields in the [settings catalog](../../general/en/settings.md).

The approximate list of names the person will see is held in the [operator guide contents](../../general/en/operator-guide-plan.md). The list does not exhaust the AI models that are allowed, and it does not promise that every build of every name passes all three points. Quantization (GGUF, GPTQ, AWQ) is a weight format of the same family, not a separate permission.

## Consequences

The operator guide includes this recommendation and the approximate list. A missing item means the guide is not done.

A provider that [ADR-0003](0003-deterministic-pipeline.md) already allows without a hard schema stays allowed.
