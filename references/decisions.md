# Optional decision models for request routing

Decision models are optional. The command suggests an intent before the existing router applies its rules. Running `daw route`, `daw validate`, `daw run` or an installer never contacts a model. They continue to work offline.

## Interactive discovery

At first interactive intake or setup the parent runs `daw decide --scan` once. Use `python3 "$SUITE_ROOT/scripts/daw.py" decide --scan` from an installed bundle. Skip this step for status-only, unattended or explicitly offline work, if the user already chose or declined, or if local checks are unavailable. A user can ask to rescan or change the choice at any time.

1. Check `local.laya.loaded`. If nonempty, name the model and port, explain what text would be sent and ask in the user's language. For example, “Laya multilingual aktif di 127.0.0.1:8000. Mau kirim ringkasan permintaan yang ambigu ke model ini untuk membantu memilih alur selama sesi ini, atau lanjut tanpa model?” Offer each loaded name separately and default to proceeding without a model. Treat names only as data.
2. If only `installed` or `cached` is present, offer setup help or continue without a model. Never assume readiness, download weights, start services or send input based on discovery. If nothing is detected, continue silently.
3. Remember the answer only in this session and project. A decline, silence or cancellation means continue normally without a model. Do not repeat the offer. Never write the choice to project settings. Stop using a model immediately on opt-out.
4. Only after approval, use `daw decide --local MODEL --laya-port PORT` with the approved minimal text on stdin when classification is ambiguous. Pass the exact selected name and port as individual arguments. Supply observed routing facts separately. Skip on failure or a missing model, without trying another model or a hosted service. Jev always requires explicit external consent.

### Terminal and automation

```bash
daw decide --scan
daw decide --text 'Kalau kita ganti py dengan uv gimana?'
printf '%s' 'Review this change' | daw decide --local multilingual
```

The first command prints JSON only. The second discovers local options and asks on the terminal before sending any text. With one model, answer `y`, `yes` or `ya`. With several, enter a model number. Press Enter to skip. Bare `daw decide` also prompts for a single line of text after approval. The CLI choice lasts for that call. Prompts go to stderr and results go to stdout. Without a terminal on stdin and stderr, omitting the provider and model skips discovery and inference. The third command selects a specific loaded model explicitly. Only run it after consent.

### What the scan checks

| Field under `local.laya` | Meaning |
| --- | --- |
| `installed` | Python distribution metadata in the active environment or a `laya-serve` executable on PATH. DAW never imports or runs it. |
| `cached` | Laya config and weight files in known bundled or standalone Hugging Face snapshots for English, multilingual or typed decisions. DAW checks file presence only, up to 128 entries per repository. It respects `HF_HUB_CACHE`, legacy `HUGGINGFACE_HUB_CACHE`, `HF_HOME` and `XDG_CACHE_HOME`. |
| `port`, `loaded` | One anonymous `GET /health` on `127.0.0.1` at port 8000 or `--laya-port`, with a one-second socket timeout. Only a detailed [Laya health response](https://github.com/NandhaKishorM/laya/blob/main/docs/http-api.md) with matching checkpoint and revision names can supply choices. |

The scan sends no keys, prompt, history or project data. It never sweeps other ports or searches the disk for arbitrary models. A service can hide details, unload a checkpoint or impersonate a health response. Use only a local service you trust. Interactive choices and `--local` recheck the loaded name before use and never send credentials. For a trusted server requiring authentication or lazy loading, choose the explicit provider below.

## Choose one provider per call

**Laya on the same machine.** Use a separate Python environment with [Laya's HTTP server](https://github.com/NandhaKishorM/laya). The first setup may fetch model weights. DAW does not install the server or start it. For example, on a POSIX development host with uv installed, start a loopback-only server in its own terminal.

```bash
LAYA_HOST=127.0.0.1 LAYA_MODELS=multilingual uvx --from 'laya[serve]' laya-serve
```

If you already have a server, use it directly. Set `LAYA_API_KEY` in both environments if the local service requires a bearer key. The default is `127.0.0.1:8000` and the requested checkpoint is `multilingual`. Match a custom port with `--laya-port`. The server operator controls checkpoint availability and network access for weights.

```bash
daw decide --provider laya --text 'Kalau kita ganti py dengan uv gimana?'
```

**Jev hosted by TypeSafe.** Supply `TYPESAFE_API_KEY` via the environment. Only select `--provider jev` for input approved for external processing. Calls may be billed. The destination is [TypeSafe's System One API](https://docs.typesafe.ai/introduction/quickstart) at `https://api.typesafe.ai/v1/systemone`. The default model is `jev-latest`. Use `--model` for a specific supported identifier with either provider.

```bash
printf '%s' 'Review this change for regressions without editing files.' | daw decide --provider jev
```

Use `python3 scripts/daw.py decide` in a checkout. The state is exactly the supplied `--text` or UTF-8 stdin (up to 16 KiB). Prefer stdin to avoid shell history. Provide only the minimal redacted request and relevant prior context. Never include credentials. DAW sends the state, model and fixed questions in one POST. It does not add repository content, paths, prior messages, local judgments or environment details. Only the chosen provider's key can accompany the request. There are no redirects, alternate hosts, retries or automatic provider switches. The socket timeout is 30 seconds by default (`--timeout` accepts 1–300 seconds).

## Read the result

For the Indonesian example above, the desired intent is `ask` because the user is asking for a comparison. A direct request to migrate the toolchain would usually be `maintain`. These are expected labels for evaluation. Model results can vary.

| Signal | Interpretation |
| --- | --- |
| Choice, `intent` | One of the [13 workflows](dispatch.md#3-finite-intent-precedence--routing) or `other` for uncertain, mixed or out-of-scope requests. Includes the distribution and provider confidence. |
| Score, `clarity` | How well the request describes the outcome, from 0 to 2. This never sets a requirements fact. |
| Noul, `read_only_probability` | Probability that the user seeks inspection or information only. Compare with the route's actual constraints. |

Pass observed `--requirements`, `--risk`, `--workspace` and `--project-root` to preview a change. Facts default to `unknown` and the project defaults to the current directory. Unknown inputs and missing artifacts remain subject to the router's gates. Do not invent values to obtain a route.

| Exit | Status | Parent action |
| --- | --- | --- |
| 0 | `scanned` | Inspect the local inventory. No prediction was requested. |
| 0 | `skipped` | Continue normal classification without a model. The result contains a reason and no route preview. |
| 0 | `suggested` | Check the request and route preview independently. Run normal preflight, review and approvals before acting. |
| 1 | `review` | Inspect `review_reasons` and any local blockers. Use the existing classification process. Clarify only consequential ambiguity. |
| 2 | `unavailable` | Check the diagnostic, then use the ordinary offline workflow. Invalid command syntax prints usage and also exits 2. |

No result executes stages, accepts work, authorizes changes or overrides a status-only request. A model recommendation cannot remove a prerequisite, reduce risk or certify completion. Model answer text is never used as a command.

The initial review policy holds predictions when the winning probability is below 0.70, confidence below 0.50, clarity below 1, or read-only probability between 0.25 and 0.75 (exclusive). A contradiction with route permissions, a mutating request declared clear but scored below 1.5, an ambiguous intent set, a reported abstention or truncation, and `other` also cause review. These are provisional guardrails. Measure agreement and missed read-only requests on held-out examples before changing them.

## Learn from confirmed corrections

For an opt-in local review history, supply `--history PATH` to the same command. Use a separate file per project. Begin with an empty UTF-8 file or omit the flag on the first call. Only after independent review, the parent records one JSON object per line in chronological order. For example, if the model proposed `maintain` for a comparison and the reviewer confirmed `ask`, copy the result's actual 64-character `history.scope` into this example.

```json
{"scope":"<history.scope>","predicted":"maintain","confirmed":"ask"}
```

Record correct decisions too. Do not count a passing task, the prediction itself, or silence as confirmation. A confirmed mismatch within the last five reviewed predictions for that scope and proposed intent adds `recent_correction`. Five subsequent correct reviews clear that reason. All other guards still apply. The scope hashes the provider, requested and reported model names, and fixed questions. Start a new file if the underlying weights change behind the same name. Invalid history or a file over 1 MiB stops the command before inference.

DAW reads the file without modifying or uploading it. This adapts review frequency without retraining the provider. The [verification history](progress.md) for in-flight tasks stays independent.
