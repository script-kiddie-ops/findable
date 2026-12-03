# Ontology

- Status: accepted, 2026-11-23
- Decision: [ADR-0004](../../adr/en/0004-ontology.md)
- Also: [ADR-0005](../../adr/en/0005-sensitivity-classes.md), [ADR-0006](../../adr/en/0006-multi-command-hitl.md), [ADR-0007](../../adr/en/0007-outbox-and-scheduler.md), [ADR-0008](../../adr/en/0008-lineage-in-database.md)

The spoken sketch is accepted. Walking four utterances fixed rules that otherwise produce two truths or leave a secret on disk. Those fixes are already in the dictionary. Judgments worth challenging in one paragraph sit just after it.

Command names, relations, and node kinds are English: they are the canonical identifiers. Tables are in the [schema](schema.md), not here. Household examples are fictitious. There is no thesaurus beside this dictionary ([ADR-0029](../../adr/en/0029-no-thesaurus.md)). A synonym of a node is its alias. The industry-word list for people does not choose a word ([ADR-0041](../../adr/en/0041-industry-words.md)).

## Dictionary

A household is a graph of nodes. Depth is not a fixed ladder from plot to shelf. A system chassis, a box, a folder, and a house are the same sort of node with different kind labels.

### Actor

Whoever causes an event.

- Human — a Telegram user: id and display name.
- System — the validity scheduler.

An actor is not a place and not "a person we remember." Aunt Lena is a node of kind `person`. The account that wrote about her is an actor.

### Node

Something named that we can ask about. Kind is a label, not its own table hierarchy: `place`, `thing`, `digital`, `person`. A node of any kind may contain others.

A node has one canonical name (nominative, as the routing AI model normalized it) and aliases: heard forms and synonyms. Aliases are how the node is recognized again. They belong to the node's catalog.

Current status is active or retired. Retire does not erase the node.

### One parent

An active node has at most one current parent. The only relation is `placed-in`. It covers both "is located in" and "is part of": a crowbar in a box, a box in a garage, a file in a folder, and a disk in a chassis are the same kind of edge ([ADR-0028](../../adr/en/0028-one-placed-in.md)). There is no `part-of` relation and no `attach` command.

`locate` sets `placed-in` and clears the previous parent. There is no separate "take out" command: taking a disk out and putting it on a shelf is `locate`.

"Where" walks parent edges upward. Moving the chassis rewrites the chassis edge only. The disk's edge stays, and its path changes because `closure` rebuilds that subtree.

```mermaid
flowchart BT
  disk["Disk"] -->|placed-in| pc["System chassis"]
  pc -->|placed-in| room["Office"]
  room -->|placed-in| house["House in Minsk"]
```

A household root has no parent: "house in Minsk", "dacha".

### Statement

A fact about a node that needs no shelf: a birthday, a note. Fields: subject node (the node the fact describes), predicate, value, sensitivity class, and optionally a valid time. The first three fields have the shape of an RDF triple: subject, predicate, object. The object here is the value as text, not a node. Sensitivity class and valid time are not part of the triple. There is no RDF store.

A physical carrier ("a notebook on a shelf") is introduced as a thing by its own command. There is no "the statement rests in the notebook" relation.

### Command and event

A command is what the utterance asks. An event is an immutable fact after the command is accepted. A clarification draft stores commands, not events.

Closed command list:

| Command | Effect | What must be known |
|---|---|---|
| `locate` | Places a node in a parent, including an ancestor chain | Node, parent, ancestors when needed |
| `retire` | Leaves the active set | Node. If it has children, a decision for each |
| `restore` | Returns to the active set | Node. If the previous parent is retired, a new parent |
| `assert` | Sets a statement | Subject, predicate, value |
| `find` | Answers and writes nothing | What we are looking for |
| `cancel` | Drops the open question and forgets the tail | A reply to that question. No household event |
| `expire` | System: a fact's validity ended | Link to the fact that had a validity time |

`find` and `cancel` create no event. The schema returned by the routing AI model includes every command in this table except `expire`. The words by which code recognizes a cancel without the AI model are in [ADR-0023](../../adr/en/0023-cancel-command.md).

Events commands leave in the history:

| Event | When |
|---|---|
| `node_introduced` | A node appeared |
| `edge_set` | The single parent and relation were set |
| `node_retired` | A node left the active set |
| `node_restored` | A node is active again |
| `statement_set` | A statement was accepted |
| `statement_expired` | A statement lost validity |
| `alias_added` | A heard name form was accepted, and the command writes no other event |

A redelivered Telegram message does not write a second batch of events.

Every event has: actor, chat, Telegram message, utterance time, record time, source command, parsing AI model name (system events have none), and the utterance bundle id. A consequence, such as retiring the contents of a box, also stores `cause_event_id`. Commands from one utterance share one bundle id.

### Projections

Computed in the same transaction as the events.

- Node card: kind, canonical name, aliases, status, sensitivity class.
- Current edge: one parent and relation type. A retired node's last edge stays as the last known place.
- Closure: all ancestors, so "everything at the dacha" does not recurse at read time.
- "Where" path: walk the current edges upward.
- Current statement: the latest `statement_set` for that subject and predicate that has not expired.
- Default search looks at active nodes. If there is no active hit and a retired one exists, the answer is the retirement trace.

Vectors and full text are built from accepted names, aliases, and accepted statements. The raw utterance is not indexed.

### Sensitivity class

| Class | Examples | Outcome |
|---|---|---|
| Ordinary | crowbar, dacha, house in Minsk, a disk's name | Write |
| Personal | a relative's name, a birthday, a precise postal address | Write after an explicit yes, with the class stored |
| Secret | password, document or card number, payment data, account balances | Write nowhere |

"Apartment in Petersburg" and "house in Minsk" are place names, ordinary class. "Street, building, apartment" is a personal statement about that place, not a new node name.

A secret command is removed from the list before the draft, the log, process logs, and the index. The reply names the kind of secret and does not repeat the value. A node that has no remaining storable command is not created. The utterance has already been in Telegram and in process memory during parsing: that is the limit; past that, the bot's disk does not see the secret. A remote routing AI model still sees the request text; a local AI model does not cross that boundary. The choice of AI model stays in configuration.

### Recognizing a node

A name from the utterance is matched to cards before any write. Word coverage decides who is in the set ([ADR-0019](../../adr/en/0019-word-coverage.md)).

Code splits a name into words: contiguous runs of letters and digits. A word of one character is not a constraint. A word of two characters is a constraint when it is not a function word in [ADR-0019](../../adr/en/0019-word-coverage.md): the match is the whole word. A word of three or more characters is a trigram constraint. An active node covers a word when the word is found in its canonical name, an alias, or the predicate or value of an unexpired statement.

A place that only points at an existing thing arrives in `ancestors`. That writes no edge and does not change the canonical name. The subject must have that ancestor in its closure. Several nodes for the ancestor's name ask which ancestor, first.

When every such word hits something, a write's candidates are the intersection, narrowed by the ancestors.

- One node: the write takes it and says how the name was read.
- Several. A write asks `which_node` inside the intersection only. The question includes the path and the statement values that are not shared by every candidate.
- The intersection is empty: the words were found, but not on one node. A write asks: the nodes that covered the most words, or a new node with the spoken name.

`find` uses a union ([ADR-0037](../../adr/en/0037-find-expands-the-set.md)). The spoken object and each query synonym are separate phrases. A phrase whose every word hits contributes its intersection, narrowed by the ancestors. A synonym phrase with an unknown word contributes nothing. Near vectors of those phrases join the union once a similarity threshold exists; until then they add no node. `find` lists every path in the union and does not open a draft. It does not use `synonyms` on a write, and a write stays on the intersection.

A word is unknown when no active node and no retired node carries it. When some words are known and some are not, a write follows the empty intersection. `find` shows the intersection of the known words and names the unknown ones: there is no exact match, and the listed nodes are not the thing that was named. The template wording is not fixed. When the active similar nodes run out, the same list is the retirement trace. When the known words do not intersect each other, there is no similar list.

Hybrid rank orders the nodes already kept. On a write, rank does not add a node from outside the intersection. On `find`, rank only orders the union.

An empty exact active set with no unknown words is checked again with full coverage on retired nodes. The trace requires full coverage. If that is empty too, there is no such thing.

Choosing an existing node applies the command. Words it did not cover leave the spoken name as a `heard` alias on the command's event. If there is no other event, the write is `alias_added`. A new node is introduced under the spoken name. Code does not invent a predicate for a bare word: a stated predicate and value arrive on `assert`.

When no word hits anything, confidence remains, with no numeric thresholds:

- High confidence it is a known node — use it and say how the name was read.
- Medium confidence, or several candidates — stop and ask.
- Low confidence — the node is new.

"Minsk house" against a live card "house in Minsk" may resolve by coverage or by this confidence. Medium confidence asks before any write.

A new leaf under parents that already exist is written immediately, and the reply says a node was created. A wholly new ancestor chain is one question for the whole chain, listed. A clash with a parent's already recorded place stops the write. The parent is not moved silently.

### Several commands

An utterance about one thing and its address is one command with an ancestor chain. An utterance about different things is a list, capped around five. The number is a parameter.

Secrets are removed first. Commands then run one by one. An unambiguous independent command becomes events immediately. The first write fork (two candidates, personal class, children of a retiring node, an ancestor assigned a different place) stops execution. Moving the subject itself, when that subject is one node, writes `edge_set` and is not a fork. A new leaf under one resolved parent writes immediately and is not a fork. Several nodes on `find` are not a fork: the reply lists them. The tail sits in the draft. The draft has no secret values.

A command with dependents is atomic. "Throw out the box" does not retire the box while its contents are active, until each child is either moved or retired. Independent commands before that point stay committed.

A draft continues only by a reply to the bot message that still holds the open question ([ADR-0020](../../adr/en/0020-draft-reply-thread.md)). Any member of an allowed chat may answer. Code applies a closed option and does not send it to the routing AI model. Any other reply text is parsed together with that draft's tail, without a database dump. A message that is not a reply is its own command and does not close the draft. Events already written are not rolled back. Secrets in any utterance are still removed and refused. A cancel inside a reply is the command `cancel`. Code recognizes the short words in [ADR-0023](../../adr/en/0023-cancel-command.md) itself and does not send them to the AI model. The draft lifetime and the "reply to this message" note are in ADR-0020.

### Validity

`valid_until` hangs on the event that introduces the fact (`edge_set`, `statement_set`) and is stored in UTC. Code computes the instant from the household time zone. The scheduler writes `expire`: for a placement and its node that is retirement; for a statement it is `statement_expired`. The actor is the system, and `cause_event_id` points at the original fact. The notification goes to the chat where the fact was recorded, as a reply to the opening message when that message is known.

Side example, not one of the four walks: "guest badge on the nightstand until Sunday" is an ordinary `locate` with a validity time. A password "until Friday" never receives a validity time: it is a secret and is not stored.

## Judgments from the walk

These can be corrected without breaking the rest of the dictionary.

1. A node has one current parent, `placed-in`. That edge covers both "located in" and "part of". The child follows the parent.
2. One thing's path is one command. Independent things in an utterance are a list.
3. A new leaf under known parents is written immediately. A new chain and a clash about the parent's place stop the write.
4. Putting something where it already is creates no event.
5. A secret is discarded as a command before the draft. A subject with no remaining storable fact is not created.
6. A draft continues by a reply to its question. A self-contained utterance does not close it. At the deadline it expires with no chat message. A late reply is not executed.
7. If no active node covered every word, unknown words on `find` yield the similar nodes for the known words and a caveat that there is no exact match. Otherwise answer with the retirement trace of those that covered every word.

## Walk

### 1. Disk in the Minsk house

Utterance: "A Samsung 870 EVO disk stands in the system chassis in the office of the house in Minsk."

Empty database. Class ordinary. One thing and its address, so one `locate`: the disk, the parent the system chassis, and the chassis's ancestors the office and the house in Minsk. Every edge is `placed-in`, including the disk in the chassis.

The chain is entirely new, so there are no events yet. One question: create "house in Minsk → office → system chassis" and record the disk in the chassis?

After "yes", one transaction and one bundle:

- `node_introduced` for the house, the office, the chassis, the disk;
- `edge_set` office `placed-in` house;
- `edge_set` chassis `placed-in` office;
- `edge_set` disk `placed-in` chassis.

The "where is the disk" projection answers: system chassis, office, house in Minsk.

Same utterance when the chassis already stands in the closet. The chassis name matches with high confidence, but the utterance places it in the office. That is a parent-place clash. The disk is not recorded and the chassis is not moved until the person chooses: move this chassis to the office, or introduce another chassis. Both outcomes are later events, after the answer.

"Minsk house" does not become a new node when a card "house in Minsk" exists and confidence is high. The reply says how the name was read. Medium confidence asks before any write.

### 2. Two things in one utterance

Utterance: "I put the screws in the nightstand in the hall and the crowbar in the red box in the garage."

The hall, the nightstand in it, the garage, and the red box in the garage already exist. The screws do not. The name "crowbar" matches two active things: a pry bar and a set.

Two independent `locate` commands. No secrets.

The first is unambiguous: a new leaf, parents known and already linked. Immediately `node_introduced` "screws" and `edge_set` into the nightstand. There is nothing new to say about the nightstand being in the hall: the edge is the same, so there is no event.

The second command stops on two candidates. The tail is empty. The draft stores only the crowbar choice and the already known parent "red box". The reply names the screws just recorded and asks which of the two things was put away.

The reply "the set" closes the draft. If the set lay elsewhere, a new `edge_set` is the move; the previous edge remains in the log. If the set is already in that box, there is no event, and the reply says so.

The dictionary does not roll back the screws because of the crowbar question.

### 3. Threw out a box with its contents

Utterance: "I threw out the tool box."

One such box is in the garage. Inside it lie a crowbar and a key set. No other "tool box" exists, so there is no identity question. If two existed, identity would be asked first, and children only after that.

One `retire`. There are children, so there are no events yet. The question: throw them out together, or say where the contents go. An active node is not left without a parent, so "keep the crowbar" without a place is not yet an answer: the box is not retired until every child has a new parent or a retirement.

"Together" is one transaction:

- `node_retired` for the box, actor the human;
- `node_retired` for the crowbar and the keys, same actor, `cause_event_id` the box retirement.

The last edges remain. Search for "where is the crowbar" finds no active node and answers with the trace: retired with the tool box, garage, who and when. Ordinary search for other active things does not mix in that trace.

"Put the key set back on the workbench" later is `restore` when the workbench is active: `node_restored` and `edge_set` `placed-in` workbench. If the workbench has since been retired, restore waits for a new parent and writes nothing until then.

### 4. Birthday and password

Utterance: "Remember, aunt Lena's birthday is 3 March, and the dacha wifi password is `<secret-value>`."

Two commands. `assert` for the birthday: subject kind `person`, predicate "birthday", class personal. `assert` for the password: class secret.

The password command is removed before the draft. `<secret-value>` does not enter the reply, the log, process logs, or the vector index. A wifi node is not created: no storable fact about it remains.

The draft contains only the birthday. The reply refuses the password by kind and asks whether to record the personal data.

"Yes" writes `node_introduced` "aunt Lena" with class personal and `statement_set` with no parent and no shelf. The actor is the human who sent the utterance.

If a later utterance asks to remember a notebook on a shelf, that is a new command about a thing. The birthday statement is not attached to the notebook.

"Yes" is applied by code only when it is a reply to the bot's question and the draft lifetime has not passed. An ordinary new message does not close the draft and does not confirm the birthday. If it contains a password again, the secret is still refused, and the value is still not stored. A reply after the deadline is not executed: the answer says the thread is stale and closed.

### 5. Two red crowbars

The household has two active things with the canonical name "red crowbar". One is in the cellar of the dacha. The other is on a shelf in the apartment in Petersburg.

"Where is the red crowbar" is `find`. Both words cover both nodes. The reply names both paths. There is no draft.

"The red crowbar at the dacha, manufacturer Milwaukee" is `assert`. The name is "red crowbar", the ancestor is the dacha, the predicate is "manufacturer", the value is "Milwaukee". The ancestor leaves one node. The write is `statement_set`. The edge and the canonical name stay.

"Where is the red Milwaukee crowbar". "Red" and "crowbar" cover both things. "Milwaukee" covers only the dacha one, through the statement value. The reply has one path: cellar, dacha.

"Where is the Milwaukee crowbar" returns the dacha one and any other thing with that value or alias, including a blue one when it exists.

"Where is the red Bosch crowbar", when "Bosch" is in no name and no statement, active or retired. There is no exact node. `find` names both red-crowbar paths and the unknown word. The reply says there is no exact match. A write of the same phrase does not accept that list silently: it is a fork, a new node or one of the known ones.

## This version

This version does not rename a node, does not merge two nodes, and does not erase a personal fact from the log or from an archive of the log. `find` answers with a place path and does not read a statement value back. The SQL script is one file that later slices edit. It does not upgrade a database file that was created by an earlier script. The first delivery has no migration. A preliminary reminder for a later version is in [open questions](open-questions.md). It is not a decision and adds no command.

## What the dictionary does not set

Name-similarity thresholds are agreed during development against a database of events and nodes ([ADR-0022](../../adr/en/0022-similarity-thresholds-later.md)); those keys have no names either. The command-list cap is 5, the setting `command_cap` ([0002](../../specs/en/0002-assert-and-batch.md)). Cancel words are [ADR-0023](../../adr/en/0023-cancel-command.md). Reply wording and the interface language are [ADR-0021](../../adr/en/0021-interface-language.md). The local copy rhythm is set in [ADR-0015](../../adr/en/0015-runtime-and-stack.md): when there have been writes since the last snapshot, a new file at most every 15 minutes, 48 of those; separately one file a day for 14 days.

Tables that fit these rules are in the [schema](schema.md). If a table is tight, change this document first, then the schema.
