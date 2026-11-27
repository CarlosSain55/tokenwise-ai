# Bahasa Melayu quality check: compression only vs. compression + "Jawab dengan ringkas.",
# answers by llama3.2, judged by qwen2.5:7b (free, local).
# Usage (from apps/api):  powershell -File scripts\run_malay_experiment.ps1
$ErrorActionPreference = "Continue"
$py = ".\.venv\Scripts\python.exe"
$judge = "qwen2.5:7b"
$prompts = "scripts\eval_prompts_ms.json"

& $py scripts\evaluate_quality.py --yes --prompts $prompts --judge-model $judge `
    --report reports\eval_MS_baseline.json *> reports\eval_MS_baseline.log
& $py scripts\evaluate_quality.py --yes --concise --prompts $prompts --judge-model $judge `
    --report reports\eval_MS_concise.json *> reports\eval_MS_concise.log
"done"
