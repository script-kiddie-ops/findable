# ADR-0037. Find adds query synonyms and near nodes

- Status: accepted
- Date: 2026-11-30

## Context

Word coverage puts a node in the set only when the spoken words hit its name, an alias, or a current statement. Rank orders that set and does not add a node outside it ([ADR-0019](0019-word-coverage.md)). The routing AI model returns the spoken names and does not invent synonyms ([ADR-0018](0018-replies-and-router-boundary.md)). Similarity thresholds are unset, and they do not decide membership when a word has already hit ([ADR-0022](0022-similarity-thresholds-later.md)).

A search for a crowbar then misses a pry bar and a wrecking bar, unless those words are already on the card. The vector tables only reorder the cards the words already kept. The household ask is the opposite: the same search returns the other names of that kind of tool.

There is no thesaurus, and a stored synonym of one node stays its alias ([ADR-0029](0029-no-thesaurus.md)). This decision does not add a stored list of tool words.

## Decision

`find` builds a union. A write stays on the spoken words and on [ADR-0019](0019-word-coverage.md).

On `find`, the routing AI model fills `synonyms`: phrases for the whole sought object, including the words that narrow it. The spoken name is not copied into the list. The list may be empty. A sought object of kind `person` gets an empty list; code clears the field when that kind is set. A synonym is not a guessed secret and not another member of the household. Other commands omit the field. Code ignores it on a write.

The phrases are query text for this request. They are not written to `node_aliases`, they are not an alias of source `synonym`, and they are not a thesaurus. The cap is the setting `synonym_cap`. This decision does not accept its initial value. The specification that implements `find` names that value before it is accepted. Past the cap, the tail of the list is dropped.

Each phrase, the spoken object and each remaining synonym, is split into words as in [ADR-0019](0019-word-coverage.md).

- A phrase whose every word hits contributes the intersection of those words, narrowed by `ancestors`.
- The spoken phrase, when it has an unknown word and some known words, contributes the similar set [ADR-0019](0019-word-coverage.md) already describes, narrowed by `ancestors`, and the reply keeps that caveat.
- A synonym phrase with an unknown word contributes no node.
- A spoken phrase with no known word contributes no node. Synonym phrases still contribute.

The vector arm embeds the spoken object phrase and each synonym phrase. A node whose name vector or current statement vector is near one of those phrases joins the union, and `ancestors` narrow it the same way. Near means the similarity threshold of [ADR-0022](0022-similarity-thresholds-later.md). This decision does not set that number. Until the number is agreed, the vector arm adds no node. The synonym arm does not wait for it.

`find` lists every place path in the union and does not open a draft. Rank only orders the union. The retirement trace stays full coverage of the spoken phrase, with no synonyms and no vector arm. An empty union is the reply that there is no such thing. `find` does not take the confidence path that introduces a node.

The system text gains one sentence: on `find`, put alternative names of the whole sought object in `synonyms`; leave the list empty for a person; do not repeat a secret; a write has no synonyms.

Russian prose says «синонимы запроса» and inflects it. The field name is `synonyms`.

## Consequences

[ADR-0018](0018-replies-and-router-boundary.md) no longer forbids invented synonyms on `find`. A write still has none.

[ADR-0019](0019-word-coverage.md) no longer forbids adding a node on `find`. A write still uses the intersection, and rank still does not add a node there.

[ADR-0022](0022-similarity-thresholds-later.md) still owns the number. The vector arm of `find` is one more use of that number. A specification that freezes the cosine still conflicts with ADR-0022.

[ADR-0029](0029-no-thesaurus.md) stands. Nothing in this decision is stored as vocabulary.

The `find` reply stays a place path ([ADR-0036](0036-statements-select-nodes.md)). A search that answers with a statement value, or that treats two predicates as the same meaning, stays in [open questions](../../general/en/open-questions.md).

The catalog gains `synonym_cap` with no accepted initial value. Slice 3 of the specifications follows this union. Until the threshold exists, that slice's vector arm adds no node.
