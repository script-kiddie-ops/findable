# ADR-0019. Word coverage when resolving a node

- Status: accepted, partially superseded by [ADR-0037](0037-find-expands-the-set.md)
- Date: 2026-11-23
- Revision: 2026-12-02. A word of two characters can be a constraint. One-character words stay out.

## Context

Two nodes may share a name. A statement already changes the projection: `assert` appends `statement_set`, the current value of a subject and predicate becomes the new one, and the history stays in `events`. Full text and vectors are built from names and from accepted statements.

Hybrid rank lifts the closer card and still leaves the other in the answer. "Where is the red Milwaukee crowbar" would then show the crowbar that has no Milwaukee. Numeric similarity thresholds stay unset: they cannot honestly drop an extra word.

There is no "edit the card" command. The canonical name and the kind are set in `node_introduced`.

## Decision

Word coverage decides which nodes are in the set. Rank only orders the nodes already kept.

Code splits `node.name` into words: contiguous runs of letters and digits. Length is the number of Unicode characters after casefold. A word of one character is not a constraint. A word of two characters is a constraint when its casefold is not in the closed function-word list below. The match is equality of that whole word with a whole word of a canonical name, an alias, or the predicate or value of an unexpired statement. It is not a trigram and not a substring. A word of three or more characters is a trigram constraint. The `trigram` tokenizer does not index a shorter token, so a node whose only tokens are shorter than three characters is still covered by this equality. Before the match, the word and the full-text content are brought to one case (Unicode casefold). `canonical_name` and `heard_alias` keep the form the AI model returned.

The function-word list is closed. Both languages apply, whatever `interface_language` is. The list is not a setting and not a catalog row. Adding a word is a change to this decision.

Russian: `на`, `по`, `не`, `за`, `из`, `до`, `от`, `но`, `же`, `ли`, `бы`, `то`, `ну`, `во`, `ко`, `со`, `об`, `да`, `ни`, `уж`, `мы`, `вы`, `ты`, `он`.

English: `of`, `to`, `in`, `on`, `at`, `or`, `an`, `as`, `by`, `is`, `it`, `be`, `we`, `he`, `me`, `my`, `do`, `if`, `so`, `no`, `up`, `am`, `us`.

A phrase whose every word is one character or a function word has no constraint.

An active node covers a word when a query for that word alone hits its canonical name or an alias in `node_fts`, or hits the predicate or value of its unexpired statement in `statement_fts`. An expired statement does not cover a word. A retired node covers a word only on the `retired` pass.

A place that only points at an existing thing goes in `ancestors`. It is not part of `node.name` and not `parent`, and no edge is written. Each ancestor is resolved by the same coverage. The subject must have that ancestor in `closure`. Several nodes for an ancestor name are a `which_node` question about the ancestor first.

The system text from [ADR-0018](0018-replies-and-router-boundary.md) also says: put a pointing place in `ancestors`; do not move the thing because of it; put a predicate and a value the person stated into `statement`, as spoken. The model does not invent a predicate for a bare word.

An `assert` command carries `statement.predicate` and `statement.value`. Other commands omit `statement`. `assert` does not change the canonical name, the kind, or the parent.

When every constraint word hits something, the candidates are the intersection of those sets, narrowed by the ancestors already resolved.

- One node: the write takes it. The reply says how the name was read.
- Several nodes. `find` lists each where-path and does not open a draft. A write command opens `which_node` for that intersection only. The question includes each candidate's path and the statement values that are not shared by every candidate. This decision does not fix the template wording.
- The intersection is empty. The words were found, but they do not meet on one node. `find` does not show partial matches. A write opens `which_node`: the nodes that covered the greatest number of words (every node tied for that count) and an option to introduce a new node with the spoken name.

A word is unknown when no active node and no retired node carries it in a name, an alias, or an unexpired statement.

When some words are known and some are unknown, the exact set is empty. A write follows the empty-intersection path. `find` builds a similar set: the intersection of the known words only, narrowed by the ancestors, active nodes first. The reply lists their paths and names the unknown words. The reply says there is no exact match. This decision does not fix the template wording. Those nodes are not presented as the thing that was named. An empty active similar set repeats that coverage on retired nodes, and the reply is the retirement trace with the same caveat. If that is empty too, there is no such thing. If the known words do not intersect each other, there is no similar set and no partial reply.

When no word hits anything, the previous confidence path remains. Thresholds and `:rrf_k` are not set. High confidence takes the known node. Medium confidence, or several candidates, asks. Low confidence introduces a new node. A phrase with no lexical hit, such as "Minsk house" against a card "house in Minsk", can still resolve that way.

Order among the nodes already kept is the existing hybrid rank of the full name phrase, nodes and statements, merged by RRF. Rank does not add a node outside the intersection and does not drop a node inside it. On `find` that limit is withdrawn: [ADR-0037](0037-find-expands-the-set.md) adds nodes. A write keeps the limit.

When the exact active set is empty and no word is unknown, `find` repeats full coverage on `retired`. The retirement trace includes only nodes that covered every word. Active nodes are not mixed into that trace. If that set is empty too, there is no such thing.

Choosing an existing node applies the parsed command. If that node did not cover every word, the spoken name is stored as an alias with `source = 'heard'`. The text lives in `events.heard_alias` on the event the command already writes (`statement_set`, `edge_set`, `node_introduced`). If there is no other event, the write is `alias_added`: `node_id` and `heard_alias` are set. The canonical name stays. Choosing a new node introduces it under the spoken name.

## Consequences

Nodes and the log remain. The two relations do not: [ADR-0028](0028-one-placed-in.md) leaves only `placed-in`. The event list gains `alias_added`. The ontology and the schema state the same rule.

Similarity thresholds stay unset until a check against a development database ([ADR-0022](0022-similarity-thresholds-later.md)). They do not decide whom to drop because of an extra word. The reply sentences this decision did not fix are in [ADR-0021](0021-interface-language.md).
