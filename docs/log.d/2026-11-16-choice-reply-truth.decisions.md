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
