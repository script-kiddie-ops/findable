# ADR-0001. Self-hosted bot, one household per instance

- Status: accepted
- Date: 2026-11-22

## Context

Findable keeps one household's memory. The interface is Telegram, in ordinary language. The first version, a librarian bot with buttons and two live databases, is not continued. The application is used at home first and shown as a working current stack. Monetization is not a goal.

It will be installed on Proxmox in a homelab, sometimes on a Yandex Cloud VM, and by someone else wherever they like. Some machines have no inbound public address. VM layout and the GPU are operated apart from this application.

## Decision

One installed instance serves one household: its own BotFather token, its own Compose, its own database file. Instances do not know about each other.

The bot pulls updates itself, long polling. Compose contains the application and, when S3 is filled in, an archive sidecar. The routing AI model image is not in Compose.

The Telegram message id is the idempotency key of an inbound utterance.

## Consequences

Household data stays on the machine of whoever installed the instance, plus in the object storage they themselves configured.

A second family is a second instance, not a tenant row in a shared database.

An inbound port and a public IP are not required for the bot to work. Search over records already accepted survives the routing AI model being down. Parsing new utterances without it stops.

Monetization, multi-tenancy, and an update storefront are outside this ADR. If they are needed, that is a new decision.
