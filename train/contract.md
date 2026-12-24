# What a training job must do  [P]

`ci/train_launch.py` calls `train/recipes/<area>.py --data train.jsonl --base DIR --params JSON --out DIR` on a Kaggle GPU
without internet. The recipe is the only part the agent writes.

- **Read** only `--data` (rows with `query`, `pos`, `neg` list, `lang`) and the base model in `--base`. No test data, no network.
- **Write** to `--out`: `config.json`, `model.safetensors`, `tokenizer.json`, `tokenizer_config.json`,
  optionally `special_tokens_map.json`, and `train_log.json`. Nothing else: no code, no pickles.
- The model must load with plain `transformers` as a sequence-classification model with **one** score per (question, passage).
- `train_log.json`: the settings used, steps, loss over time, minutes, GPU name. No texts.
- Do not print training texts. Stop within the hours given in the experiment; the job is killed after that.
- Choose nothing by looking at a test. If a stopping point has to be chosen, hold out part of the training file.
- Allowed imports are listed in `ci/experiment.py`.
