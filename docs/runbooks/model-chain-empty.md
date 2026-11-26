# Runbook: no model can answer (the model chain is empty)

Written 2026-11-22 against `250b2449`. Back to the [runbook index](README.md).

## Symptom

`./voice-os check` prints, among its lines that do not change the exit code:

```text
Model (config/agent.txt, config/cloud-models.txt): No model is configured.
```

or `No model is ready.` followed by up to three models' reasons, such as these (`ModelChain.ready`,
`src/voice_os/llm.py`; `src/voice_os/models.py`):

```text
the local model: The local model server is not running. Start Ollama first.
the local model: No local chat model is installed. Installing one is your decision; nothing was downloaded.
the local model: Memory is too low to load a local model: … MiB free, … MiB needed for ….
Groq openai/gpt-oss-120b: GROQ_API_KEY is not set.
```

"model status" by voice says the same (`ModelChain.status`).

Fixed commands (open, scroll, dictation, approve, stop) still work: they never ask a model. Autopilot plans,
"summarize this page" with a model, explanations, code changes and model rewrites refuse or fall back (a page summary
falls back to the page's own key sentences).

## Cause

The chain is the cloud providers named on the `providers` line of `config/agent.txt`, in that order, then the local
model last (`llm.agent_chain`, `llm.default_chain`); `providers local` keeps only the local model. A model is ready
when:

- a cloud provider: its key is set in the environment or in `~/.config/voice-os/.env` (mode 600, never in the
  repository), its address is https, and it has not just said it has no credit (`CloudModel.ready`);
- the local model: an Ollama server answers at the address in `config/local-model.txt` (default
  `http://127.0.0.1:11434`, model `qwen3:0.6b`), on this computer only, with a chat model installed that fits in free
  memory now (`models.ModelManager.choose`, `src/voice_os/models.py`).

"No model is configured." means the chain has no model at all; "No model is ready." means every model in it gave a
reason, listed after it.

## Fix

1. Read the reasons (reads only): `./voice-os check`, or say "model status".
2. A cloud key: put the provider's key in `~/.config/voice-os/.env` as `NAME=value` and `chmod 600` the file
   (`docs/AUTONOMY.md` names each provider's variable). A key is yours; an agent never writes or reads it. Using a paid
   provider needs Ahmad's word.
3. The local model: starting Ollama (`ollama serve`, or its service if you set one up) **needs Ahmad's word**, as
   does pulling a model (`ollama pull qwen3:0.6b`, a model download). "Memory is too low to load a local model" clears
   when memory is freed; Voice OS kills nothing to make room.
4. To keep everything on this computer, write `providers local` in `config/agent.txt` (your setting; then only the
   local model is asked).

## Confirm

`./voice-os check` prints `Model (…): <a model> answers.` instead of the lines above; "model status" by voice says the
same. Then a request no fixed command covers, for example "autopilot open my documents folder", gets a plan.
(MANUAL-PENDING: not run for this page.)
