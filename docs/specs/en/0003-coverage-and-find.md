# Slice 3. Word coverage and `find`

- Status: accepted, 2026-11-30. This acceptance does not fill `app/`. The executor waits until slice 2 is done. The orchestrator starts it.
- Revision: 2026-12-02. A new leaf under one resolved parent is written here. A word of two characters can be a constraint ([ADR-0019](../../adr/en/0019-word-coverage.md)).
- Revision: 2026-12-03. The caveat slot keeps the phrase spelling. A named place that is not the resolved parent's current parent is `not_in_slice` and writes nothing.
- Sources: word coverage [ADR-0019](../../adr/en/0019-word-coverage.md), the `find` union [ADR-0037](../../adr/en/0037-find-expands-the-set.md), full text in the [schema](../../general/en/schema.md), reply catalog [ADR-0021](../../adr/en/0021-interface-language.md), the place path [ADR-0036](../../adr/en/0036-statements-select-nodes.md).
- Checks, once the application tree exists: [ADR-0016](../../adr/en/0016-agent-workspace.md). This file adds no scanner.

The commands arrive as a structure. Nothing in this slice reads Telegram or calls an AI model. The database is a temporary SQLite file. One connection writes it. Slices 1 and 2 stay as specified. This slice adds full text and resolution by words.

## In this slice

1. FTS5 with the `trigram` tokenizer, shipped with SQLite. Indexed text is the Unicode casefold of each active node's canonical name and aliases, and of the predicate and value of each unexpired statement. The columns keep the stored spelling. A word of one character is not indexed and is not a constraint. A word of two characters is not a trigram. It is a constraint when it is not in the ADR-0019 function-word list, matched as a whole casefolded word. A word of three or more characters is indexed and is a constraint.
2. `find`. The caller supplies the sought phrase and `synonyms`. `synonym_cap` is 4. The function receives that number as an argument and does not read a settings file. Phrases past the cap are dropped. The rest still run. Synonyms are not written anywhere.
3. The `find` set is the union in ADR-0037. The vector arm adds no node. This slice does not load `sqlite-vec`, does not call an embedding AI model, and does not guess a cosine.
4. A write with `lookup` true resolves the name, and each ancestor name, by the same coverage. Exactly one node applies the write from slice 1 or slice 2. The reply says how the name was read.
5. `find` lists every place path in the set and does not open a draft. Order is ascending `nodes.id`. Rank does not run. Slice 6 may replace that order.

A command with `lookup` false or omitted keeps the id path of slices 1 and 2. A null id on that path still introduces a leaf, as slice 1 says.

## Not in this slice

A later slice specifies these. The command writes nothing for them. Commands already committed in this call stay committed. The tail after the stopping command is not run and is not stored. `find` itself does not stop the tail: an empty set is an answer.

- `which_node` and every other draft. Several candidates, an empty intersection, or an ancestor name that is not exactly one node are `not_in_slice`.
- The confidence path when the subject has no known word and the parent does not resolve to exactly one active node. Thresholds stay unset ([ADR-0022](../../adr/en/0022-similarity-thresholds-later.md)). A write in that case is `not_in_slice`. `find` answers that there is no such thing, unless a synonym phrase still contributes a node. A subject with no known word and a parent that is exactly one active node is in this slice: a new leaf.
- Vectors, RRF, `:rrf_k`, and a rebuild when the embedding AI model changes.
- `heard_alias` and `alias_added` on this slice's exact one-node hit: that hit covered every constraint word, so no heard alias is written. Slice 4 writes `heard_alias` when a draft choice applies a command to an existing node that did not cover every spoken word. Slice 8 uses the same rule. A query synonym is not stored.
- `retire`, `restore`, `cancel`, `expire`, personal confirmation, `valid_until`.
- A `find` reply whose content is a statement value. The answer is the place path.
- Telegram, `outbox`, `ops_events`, the routing AI model.

`not_in_slice` wins when the command matches this list, even if a precondition is also broken.

## Caller input

Slice 2's batch input still applies, including `command_cap` 5, the message id, and secrets. `find` is an additional command. It carries `node.name` as the sought phrase, `synonyms` as a list of phrases, and `ancestors` as ids or as names. `node.kind = person` clears `synonyms` before the search. Other commands omit `synonyms`. Code ignores `synonyms` on a write.

`lookup` is true or false. When it is true, `node.id` is null and `node.name` is the phrase to resolve. Ancestor names on that command are resolved the same way. When it is false, ids are required as in slices 1 and 2.

`find` always resolves. It has no `lookup` and no `node.id`.

## What the function returns

`apply_commands` returns one outcome per command. `render_command_replies` joins catalog sentences with one newline. A line that names a node repeats once per node, in ascending `nodes.id`. aiogram catalogs are not used.

| Outcome | When | Reply situation |
|---|---|---|
| `answered` | `find` built a set, a similar set, a retirement trace, or an empty union | Found one, Found several, No exact match, Retired, or Nothing |
| `recorded` | A lookup resolved one node and the write committed | How the name was read, then the slice-1 or slice-2 recorded block |
| `unchanged` | A lookup resolved one node and the place or the statement was already that | How the name was read, then the unchanged block |
| `not_in_slice` | Listed above, including several candidates | No catalog sentence |
| `rejected` | A broken precondition of an in-slice command | No catalog sentence |
| `duplicate` | Slice 2's same message | No catalog sentence |

`find` writes no `correlations` row and no `events` row. A batch that is only `find` still inserts `inbound_messages`, so the same message does not answer twice. A unique conflict is `duplicate`.

## Coverage

Code splits a phrase into words: contiguous runs of letters and digits. A word of one character is dropped. A word of two characters is dropped when its casefold is in the ADR-0019 function-word list. Each remaining word and the indexed text are casefolded before the match. A remaining word of two characters matches by equality of the whole word. A remaining word of three or more characters matches by one trigram query.

An active node covers a word when that word alone hits its casefolded canonical name or alias in `node_fts`, or the predicate or value of an unexpired statement in `statement_fts`. An expired statement does not cover a word. The active query does not return a retired node. The retired query does not return an active node.

A phrase whose every remaining word hits contributes the intersection, narrowed by ancestors already resolved. Ancestors narrow through `closure`, `depth > 0`.

For `find`, each phrase is the sought name or one kept synonym:

- Every word hits: that intersection joins the union.
- The sought phrase has an unknown word and some known words: the intersection of the known words, active first, joins the union, and the reply keeps the caveat. Those nodes are not the thing that was named.
- A synonym phrase with an unknown word joins nothing.
- The sought phrase has no known word: it joins nothing. Synonym phrases still join.
- Known words that do not meet: that phrase joins nothing. `find` does not show a partial set for that phrase.

A word is unknown when no active node and no retired node carries it.

The retirement trace runs only when the sought phrase has no unknown word, its active intersection is empty, and no synonym joined a node. It is full coverage of the sought phrase on retired nodes. Synonyms and the vector arm do not enter it. Active nodes are not mixed in.

## Find replies

The where-path walks current edges upward: the parent name, then each ancestor toward the root, joined by `", "`, in stored spelling. A node with no edge has an empty path. The catalog row is still used. Slots are not translated.

| `interface_language` | One node, no caveat |
|---|---|
| `ru` | `{имя}: {путь}.` |
| `en` | `{name}: {path}.` |

| `interface_language` | Several nodes, no caveat |
|---|---|
| `ru` | `Нашёл несколько. {имя}: {путь}.` once per node |
| `en` | `Found several. {name}: {path}.` once per node |

| `interface_language` | Known and unknown words |
|---|---|
| `ru` | `Точного совпадения нет: нет «{слова}». Похожие: {имя}: {путь}.` |
| `en` | `No exact match: no "{words}". Similar: {name}: {path}.` |

`{слова}` and `{words}` are the unknown words in the spelling of the phrase, in phrase order, joined by `", "`. Casefold is only for the match. The similar lines repeat once per node.

| `interface_language` | Retirement trace |
|---|---|
| `ru` | `{имя} выбыла {след}. Последнее место: {путь}. {кто}, {когда}.` |
| `en` | `{name} retired {trace}. Last place: {path}. {who}, {when}.` |

`{след}` and `{trace}` are empty in this slice. `{кто}` and `{who}` are the `display_name` on the event that set `retired`, when that event exists. `{когда}` and `{when}` are that event's `recorded_at`. Slice 5 may fill the trace.

| `interface_language` | Empty union |
|---|---|
| `ru` | `Такой вещи нет.` |
| `en` | `There is no such thing.` |

Worked example. Two active things, both canonical name `красная монтировка`. The first is `placed-in` `погреб`, and `погреб` is `placed-in` `дача`. The second is `placed-in` `стеллаж`, and `стеллаж` is `placed-in` `квартира в Питере`. An active thing `фомка` is `placed-in` `погреб`.

- `find` name `красная монтировка`, no synonyms. Both crowbars. No draft, no event. `ru` lines, lower id first: `Нашёл несколько. красная монтировка: погреб, дача.` and `Нашёл несколько. красная монтировка: стеллаж, квартира в Питере.`
- After an ordinary `assert` on the dacha crowbar, predicate `производитель`, value `Milwaukee`: `find` name `красная монтировка Milwaukee` answers `{имя}: погреб, дача.` for that one node.
- `find` name `монтировка`, one synonym `фомка`. The union has both crowbars and the pry bar. The synonym is not stored.
- `find` name `красная монтировка Bosch`, and `Bosch` is on no card. The reply says there is no exact match, names `Bosch`, and lists both crowbar paths. A `lookup` write of that same name is `not_in_slice` and writes nothing.

## Lookup write

Each ancestor name must resolve to exactly one active node. Zero or several is `not_in_slice`. Resolved ids are then the ancestor check from slice 2.

When a resolved parent already has a current parent, and the command names a different place as that parent's parent, the write is `not_in_slice`. It is not `ancestor_not_held`. Slice 4 opens `parent_conflict` for that ancestor. The subject is not written.

The subject's name must resolve to exactly one active node, except the new-leaf case below. Several nodes or an empty intersection of known words is `not_in_slice`. The one node is then the `node.id` of the slice-1 `locate` or the slice-2 `assert`. A different parent than the current edge is still `not_in_slice`. Slice 4 writes that move and does not open `parent_conflict` for it.

New leaf. `lookup` is true, every ancestor name and the parent name resolve to exactly one active node, and the subject phrase has no known word. This slice introduces the leaf as slice 1 does: `node_introduced` and `edge_set` `placed-in` under that parent, sensitivity `ordinary`, one correlation, no draft. The spoken subject name is the canonical name. This is not the confidence path.

Worked new leaf. `погреб` is an active place. `lookup` true, `locate`, name `изолента`, kind `thing`, parent name `погреб`. One `node_introduced` and one `edge_set`. The reply is the new-thing row and the recorded-place row. No draft.

The first reply line is the catalog:

| `interface_language` | How the name was read |
|---|---|
| `ru` | `Понял как «{каноническое имя}».` |
| `en` | `Read this as "{canonical name}".` |

`{каноническое имя}` and `{canonical name}` are the stored `canonical_name`. Further lines are the recorded or unchanged block of that command.

## Database shape in this slice

The single SQL script gains `node_fts` and `statement_fts`. Tokenizer `trigram`. Later slices edit that same script. This slice does not create vector tables.

Every write of a canonical name, an alias, or a statement updates the index in the same transaction, including the locate and assert paths of slices 1 and 2. The indexed text is casefolded. A retired node is absent from the active index and present in the retired index. An expired statement leaves the statement index.

`PRAGMA foreign_keys = ON` and WAL on the writer connection. `events` stays append-only.

## Forbidden

- Calling Telegram, the network, an AI model, or an embedding library from this slice's tests or from `apply_commands`.
- Storing a synonym list, utterance text, a secret value, or a token.
- Opening a draft, writing `alias_added`, or adding a node because a vector was near.
- Letting rank drop or add a node. On a write, the set is the intersection only.
- Showing a partial `find` set when the words do not meet, except the known-word similar set with its caveat.
- Mixing retired nodes into an active set.
- A second writer connection, the `asyncio` loop, Litestream, or a settings file.
- A chat reply whose wording is not the catalog row.

## How to check

Pytest, temporary file, no network. `command_cap` is 5. `synonym_cap` is 4.

1. The worked fixture. `find` for `красная монтировка` returns both paths, writes no event, and matches the `ru` and `en` lines.
2. The Milwaukee assert, then `find` for `красная монтировка Milwaukee`, returns only `погреб, дача`.
3. `find` for `монтировка` with synonym `фомка` returns both crowbars and `фомка`. No synonym is stored. A fifth synonym phrase is ignored.
4. `find` for `красная монтировка Bosch` returns the caveat and both crowbar paths. The caveat contains `Bosch`. The same name with `lookup` true and `assert` writes nothing and is `not_in_slice`.
5. `find` for a phrase whose words hit nothing returns `Такой вещи нет.` and `There is no such thing.`
6. `lookup` true, `assert`, name `красная монтировка`, ancestor name `дача`, predicate `производитель`, value `Milwaukee`. One `statement_set`. The reply starts with `Понял как «красная монтировка».` The edge count stays 1.
7. Two candidates, or an ancestor name that matches two nodes, is `not_in_slice` and writes nothing. A previous committed command in that call stays.
8. Active place `погреб` and a thing whose only name is `ПК`, placed in it. `find` for `ПК` returns that path. `lookup` `locate` of `изолента` into `погреб` writes the new leaf. `find` for `ПК` does not return a thing named `пакет`. `find` for `на` returns `Такой вещи нет.` A `lookup` `locate` of one resolved thing onto a different parent is `not_in_slice` and writes nothing.
9. A retired node that covers every word, with no active hit and no unknown word, is returned on the Retired row and is not mixed with an active node that missed a word.
10. `node.kind = person` on `find` drops `synonyms` before the search.
11. The same message id returns `duplicate` and does not add a row.
12. Active `корпус` whose parent is `кладовка`, and active place `кабинет`. A `lookup` `locate` of a new `диск` whose parent is `корпус`, with `кабинет` named as that parent's place, is `not_in_slice` and writes no event. It does not open a draft.

## Safety plane

When this slice is implemented in the application tree, the change is not done until the local command from ADR-0016 has run: `ruff`, `mypy` strict, `pytest` on a temporary database, `bandit` at medium, `gitleaks` with `--redact`, local Semgrep `p/python`, and Snyk on that tree. This repository of project documentation does not grow a second scanner. The command does not need a token, Telegram, or a live AI model.
