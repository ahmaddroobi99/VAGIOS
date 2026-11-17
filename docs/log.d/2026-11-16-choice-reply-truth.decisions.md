# Decisions: the choice reply says what went out (branch fix/choice-reply-truth, 2026-11-16)

Per-batch entry file. Ahmad, 2026-11-16 (N5 of the I-1 fix review): "correct the misleading 'did not leave this
computer' response … derive the response from the actual execution record, not from an assumed local/cloud route. It
must distinguish successful transmission, attempted transmission, and local-only execution."

## 2026-11-16 — the reply after a pick, from what the request sent

- **Before.** "I matched your words; the list itself did not leave this computer." (`choose.py`) and "… the folder
  names did not leave this computer." (`folderpick.py`) were said whenever the pick was not the model's own. That
  included a pick where the list had gone to a cloud model, with approval since I-1, and its answer could not be used.
- **Now.** `options.choose` records, from the request it made, what went to a cloud model (`Choice.sent`: nothing,
  "words", or "words,list") and whether the model answered (`Choice.answered`). `options.match_note` makes the
  sentence from that record:
  - Successful transmission, unusable answer: "The cloud model got your words and the list, but I could not use its
    answer, so I matched your words myself."
  - Attempted transmission (the request failed): "I tried to send your words and the list to the cloud model, but the
    request failed, so I matched your words myself."
  - The list never sent (local model, no model, or only the words to a cloud model): today's sentence, which is true
    then.
  - A pick the model made adds nothing: its question already said what goes.
- **Whether a model is cloud** is `report.is_cloud` of the model the request went to: since I-1 that is the bound
  route's chain, so a cloud model gets the request only after its question.
- **Alternative not taken:** naming the provider in the reply. The question before the send already names the models
  (I-1), and the reply stays short.
- **Not changed:** the I-1 questions, the sends themselves, and the summary replies (a summary says the model's words
  or the key sentences, and claims nothing about what stayed here).

## 2026-11-16 (night) — independent review (`ee02d40`): request changes; the record now comes from the request

The reviewer probed with a real `CloudModel` and found the first version still not derived from the execution record.
- **What it did:** "cloud" was read from the chain's first ready model before the request (`is_cloud(model)`), and
  "answered" meant the chain answered. Shipped routes end with the local model, so a cloud request that failed
  followed by an unusable local answer was reported as "The cloud model got your words … but I could not use its
  answer" (F1).
- **The words:** a words-only send was not told apart from local-only execution (F2).
- **Requests never made:** a deadline that stopped the chain before any request was reported as "I tried to send" (F3).
- **Fixed:**
  - `llm.ModelChain.ask` records each model it actually asked: (label, a cloud model by `report.is_cloud`, it
    answered). A model skipped as not ready, or never reached, is not in it.
  - `options.sent` reads that record, or one attempt for a single model.
  - `Choice` keeps `cloud` ("", "answered", "failed"), `with_list` and `local_answered`, and `match_note` says:
    - a cloud model that got the words and the list but answered unusably: "A cloud model got your words and the list,
      but I could not use its answer, so I matched your words myself.";
    - a cloud model that got only the words: "A cloud model got your words, not the list, and I matched its answer to
      the list on this computer." (its answer used), or "… but I could not use its answer, so I matched your words
      myself.";
    - a failed cloud request: "I tried to send your words (and the list) to a cloud model, but the request failed, so
      I matched your words myself.", or, when the model on this computer then answered, "…; the model on this computer
      helped me match them." / "…; the model on this computer could not help either, so I matched your words
      myself.";
    - local-only execution, or no request at all: "I matched your words on this computer; nothing left it."
  - F4: the record uses `report.is_cloud` for stand-ins and real models alike.
  - F5: an actor test now covers `choose.py`'s reply.
- **A choice for Ahmad (F2's second half):** a pick the model made itself adds nothing. Its I-1 question already
  named the cloud models, and a local model's pick claims nothing. Saying who picked on every pick would lengthen every
  pick reply.

## 2026-11-16 (night) — re-check (`358b504`): the code holds; one test added

The reviewer reran its probes with a real `CloudModel` (fake opener: 429, or an answer) and fake local models.
- **What holds:** every reply follows from the models reached, and each sentence is true for its record: fall-through
  to the local model, two cloud models, words only, a deadline before any request, stand-ins, local, none.
  `choose()` always gets a fresh chain.
- **E1, corrected:** no test used a real `CloudModel`, so recording "cloud" from a `cloud` attribute (which real
  providers lack) passed every test while bringing back the misleading reply. A test now runs a real `CloudModel`
  that answers and one that fails with 429, each in a chain with a local model; that mutation now fails it.
- **Left as they are, for Ahmad to see:**
  - W1. A `CloudModel` that refuses inside its own `ask` before any request (its models out of credit after binding;
    its own deadline) is recorded as a failed cloud attempt. The reply then says "I tried to send", which overstates
    and never understates.
  - N1. `ModelChain.attempts` is state on the chain. Only fresh chains are read today; carrying the attempts on the
    `Answer` would remove the latent hazard.
  - N2. Every local pick now says "I matched your words on this computer; nothing left it." It used to say "… the
    list itself did not leave this computer."
  - N3. A model's own pick says nothing about where the request went.
