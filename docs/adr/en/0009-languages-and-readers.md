# ADR-0009. Russian for people, English for agents

- Status: accepted, partially superseded by [ADR-0026](0026-english-terms-and-coding-copy.md)
- Date: 2026-11-22

## Context

People and executors both read the project documentation. An executor may be a person or an agent. The architect speaks Russian with the product owner. Industry names and agent tokenizers are steadier in English. The bare word "model" confuses a neural network with a data model.

Documents have to be readable by both without a separate machine dialect: short rules, canonical identifiers, explicit statuses.

## Decision

Every narrative document and every ADR exists twice: `general/ru` and `general/en`, `adr/ru` and `adr/en`. Which copy is coded from, and which word Russian prose uses, is [ADR-0026](0026-english-terms-and-coding-copy.md). The sentence that made Russian the first reading is withdrawn.

Canonical identifiers are English: tables, columns, commands, relations, node kinds, event types, sensitivity classes. In prose a neural network is an AI model. The routing AI model parses an utterance. The embedding AI model computes vectors. "Model" without the AI prefix does not mean a neural network.

A clash of meaning is fixed in both languages in the same change. An agent does not invent a third behavior. Precedence: the later accepted ADR, then the ontology for domain meaning, then the schema.

How an agent reads the project documentation is written in `AGENTS.md`.

## Consequences

A change to one language without the other is unfinished.

A new ADR gets one number and two files.
