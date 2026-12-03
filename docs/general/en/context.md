# Context

Findable is a family's memory of a household. People write ordinary sentences in Telegram: they put a thing somewhere, ask where it is, say it is gone, or leave a statement such as a birthday. The bot parses the sentence, asks when the sentence is ambiguous, and keeps a trace of who changed what.

A household is deep and uneven: an apartment, a dacha, a house, outbuildings, rooms, cabinets, shelves, boxes, compartments. Some things are composite: a disk is part of a system chassis, and the chassis stands in an office. Digital containers (a file in a folder) and statements with no shelf (a person's birthday) belong in the same memory.

Household examples in this project documentation are fictitious.

## First version

The librarian bot (books, rooms, shelf and rack, buttons, substring search, PostgreSQL plus a SQLite mirror) stays as context. It rehearsed "family, Telegram, a thing has a place." The book catalog, button wizards, and two live databases are not carried forward. The application is written again.

## Who this project documentation is for

First for one household, and as a demonstration of a current stack: data, lineage, a container install, local AI models. Monetization is outside the decisions. Instances do not share data.

## Where it runs

Development uses a home Proxmox host, sometimes a VM in Yandex Cloud. Someone else runs the same Compose wherever they like. Qwen already running on vLLM and on Ollama is a neighboring service: this project documentation stores only how to call it. VM layout and the GPU are not designed in this repository.
