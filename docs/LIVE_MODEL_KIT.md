# Live-model validation kit — for B

Mynd's language organ and reasoning loop have only ever run
against a fake voice in the build sandbox. This kit runs them
against a real local model on your machine and writes one
evidence file. You send that file back; that's the whole job.
Nothing here touches your real Mynd home — the script works in
a throwaway folder and deletes it.

## What you need

- Your Windows PC with Python 3.11+ (check: open PowerShell,
  run `py --version`).
- The rhi-mynd repo folder (the same one you push from), or
  `pip install rhi-mynd` plus this script from the repo's
  `scripts/` folder. Easiest: run it inside the repo folder.
- About 2 GB of free disk for the model, and internet for the
  one-time model download and the catalog questions.

## Step 1 — install Ollama

1. Go to https://ollama.com/download and install the Windows
   version. It runs in the background (look for the llama icon
   in the system tray).
2. Open PowerShell and pull a small model:

   ```
   ollama pull llama3.2:3b
   ```

   (`qwen2.5:3b` also works if you prefer it — the script
   picks whichever it finds.)

## Step 2 — run the check

In PowerShell, from the repo folder:

```
py scripts\live_model_check.py
```

It prints each stage as it runs. The first model call loads
the model into memory, so give it a minute. When it finishes
it writes **`live_model_evidence.json`** in the same folder.

## Step 3 — send the file back

Drop `live_model_evidence.json` into the chat. That file is
the complete result: model name, timings, scores, and the
honest limits. If something failed, the file says so plainly —
send it anyway; a recorded failure is evidence too.

## What it measures

1. **Grounded answers.** Mynd memorizes 50 fixed facts, then
   the model answers 20 questions using Mynd's retrieved
   memory as context. An answer counts only if the expected
   fact is in the retrieved context *and* in the model's
   answer. The same model also answers with no context, so we
   can see what the memory actually adds.
2. **Research control.** The research loop runs against a
   fake in-memory corpus — the known-good control. Research
   extraction is deterministic by design (no model in that
   path), so this is a baseline, not a model test.
3. **Reasoning with live proposals.** The model proposes
   step-by-step plans; Mynd's gate checks every step and
   verifies outcomes. A bad proposal can't execute past the
   gate — this measures the propose→gate→verify loop with a
   real proposer.
4. **Card catalog.** Three questions through the catalog:
   two answerable ("capital of France", "who wrote Pride and
   Prejudice") and one unanswerable control (the mayor of
   Atlantis) that passes only if Mynd abstains instead of
   making something up. Every claim in an answer must carry
   its source.

## Troubleshooting

- **"Ollama did not answer"** — Ollama isn't running. Start
  it from the Start menu (or run `ollama serve` in
  PowerShell), then re-run the script.
- **"no models pulled"** — run `ollama pull llama3.2:3b`.
- **Model not found for a name you passed** — list what's
  installed with `ollama list` and pass an exact name:
  `py scripts\live_model_check.py --model qwen2.5:3b`.
- **First run is slow** — normal; the model loads on the
  first call. Later calls are faster. Per-call timeout is
  120s; raise it with `--timeout 300` on a slow machine.
- **Catalog questions fail** — they need internet. Per-
  question failures are recorded in the evidence file; the
  rest of the run still counts. `--skip-catalog` skips that
  stage entirely.
- **`py` not recognized** — Python isn't installed or isn't
  on PATH. Install from https://www.python.org/downloads/
  and tick "Add python.exe to PATH", or use `python` instead
  of `py`.

## Honest limits

These are synthetic fixed tasks, not a general intelligence
test. Grounded scoring is keyword-based: a model that
paraphrases around the expected word can score a miss while
being right — the per-question previews in the evidence file
let us judge those by eye. Catalog results depend on live
third-party sources. Timings are single-machine. No score
here becomes a 15D score or a label — the scoring gate stays
closed; this kit produces evidence for the register, nothing
more.
