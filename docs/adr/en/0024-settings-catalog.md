# ADR-0024. Settings catalog

- Status: accepted
- Date: 2026-11-23

## Context

Setting names were scattered through the stack, the schema, and the secrets decision. Some fields had no name, some had a starting value and no field, and the similarity thresholds had neither. There was no single place that showed what a cold restart does and what a change into the already running process does.

## Decision

The catalog in [general/en/settings.md](../../general/en/settings.md) and [general/ru/settings.md](../../general/ru/settings.md) is the list of settings identifiers and secret file names. English identifiers in it are canonical.

A filled initial value is the accepted starting value. A dash, and the marks "decide later" and "not decided yet", are not a value and are not a behavior.

This decision does not set similarity-threshold numbers or key names ([ADR-0022](0022-similarity-thresholds-later.md)). It does not choose how settings change from the chat. It does not decide what happens to the projection when `embedding_ai_model` changes. Both questions stay in the [open questions](../../general/en/open-questions.md).

The non-secret store is one read-only YAML file. Its path on disk is a delivery detail and has no name in the catalog. Secrets are the catalog's files under `/run/secrets`. Environment variables may override non-secret keys on a list this decision does not name. They do not carry secrets.

## Consequences

The stack points at the catalog and does not keep a second list of names. The operator guide, when it is written, takes names from here and does not invent its own. A specification that introduces another setting adds a row to both languages of the catalog in the same change.
