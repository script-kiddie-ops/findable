# ADR-0026. English terms in Russian prose, English copy for coding

- Status: accepted
- Date: 2026-11-23

## Context

[ADR-0009](0009-languages-and-readers.md) made the Russian copy the first reading for a person and the English copy the agent's working text. The glossary translated industry terms into its Russian column, and Russian prose used that column.

The product owner reads Russian. An agent or a programmer writing code is steadier on English names: the industry's landscape, and the vocabularies of neural networks, are worked out in English. That must not switch the conversation with the product owner to English.

## Decision

The ADR-0009 sentence "Russian is the first reading, English is the agent's working copy" is withdrawn. This ADR holds instead.

English documents are the precise copy. An AI agent and a human programmer code from them. Russian documents are secondary: the same decisions for a person to read. A clash of behavior is fixed in both languages in the same change. A third behavior is not chosen. While the copies disagree, code follows the English sentence and the Russian sentence is brought to it.

Conversation between an AI agent and the product owner stays in Russian. Instructions for AI agents, the documents they code from, and conversation between agents are in English.

The glossary ([general/en/glossary.md](../../general/en/glossary.md), [general/ru/glossary.md](../../general/ru/glossary.md)) marks which word Russian prose uses. Mark `en`: the Russian sentence writes the English term from the English column, with no case ending. Mark `ru`: the Russian sentence keeps the Russian word. A row exists for a term the project documentation uses. The definition is the Findable use.

This does not rewrite the bot's reply catalog. The `ru` and `en` templates stay as in [ADR-0021](0021-interface-language.md).

Code identifiers stay English, as in ADR-0009. "AI model" is not shortened to "model".

## Consequences

Russian copies of the project documentation use the English term where the glossary mark is `en`.

`AGENTS.md` repeats: Russian with the product owner, English for code and for instructions to an agent.
