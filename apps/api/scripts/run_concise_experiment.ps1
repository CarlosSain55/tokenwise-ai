# Compare prompt-only compression with two concise-answer wordings, judged by a
# larger free local model. Writes reports/eval_*.json and logs to reports/*.log.
# Usage (from apps/api):  powershell -File scripts\run_concise_experiment.ps1
$ErrorActionPreference = "Continue"
$py = ".\.venv\Scripts\python.exe"
$judge = "qwen2.5:7b"

& $py scripts\evaluate_quality.py --yes --judge-model $judge `
    --report reports\eval_A_baseline.json *> reports\eval_A_baseline.log
& $py scripts\evaluate_quality.py --yes --concise --judge-model $judge `
    --report reports\eval_B_long.json *> reports\eval_B_long.log
& $py scripts\evaluate_quality.py --yes --concise --instruction "Be concise." `
    --judge-model $judge --report reports\eval_C_short.json *> reports\eval_C_short.log
"done"
