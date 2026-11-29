"""Prompt optimization use case, kept independent of HTTP and persistence."""

from app.core.config import settings
from app.engine import semantic
from app.engine.brevity import add_concise_instruction
from app.engine.compression import RULE_DESCRIPTIONS, compress
from app.engine.jaccard import detect_similar_lines
from app.engine.relevance import analyze_relevance
from app.engine.text import negation_mismatch, tokenize
from app.engine.tokenizer import count_tokens, percentage
from app.features.optimization.schemas import (
    AppliedChange,
    OptimizationRequest,
    OptimizationResponse,
    RelevanceAnalysis,
    SentenceRelevance,
    SimilarityFinding,
)

SEMANTIC_PAIR_THRESHOLD = 0.85
MAX_SIMILARITY_LINES = 200


def _similar_lines(text: str) -> list[SimilarityFinding]:
    """Advisory redundancy hints: lexical always, meaning-based when available."""
    lines = text.splitlines()
    findings = {
        (m.first_line, m.second_line): SimilarityFinding(
            first_line=m.first_line,
            second_line=m.second_line,
            score=m.score,
            method="lexical",
            opposite_meaning_risk=negation_mismatch(
                lines[m.first_line - 1], lines[m.second_line - 1]
            ),
        )
        for m in detect_similar_lines(text, max_lines=MAX_SIMILARITY_LINES)
    }

    embedder = semantic.get_embedder()
    if embedder is not None:
        numbered = [
            (number, line.strip())
            for number, line in enumerate(lines, start=1)
            if len(tokenize(line)) >= 3
        ][:MAX_SIMILARITY_LINES]
        if len(numbered) > 1:
            matrix = embedder.pairwise([line for _, line in numbered])
            for i, (first, first_text) in enumerate(numbered):
                for j in range(i + 1, len(numbered)):
                    second, second_text = numbered[j]
                    score = matrix[i][j]
                    if (
                        score >= SEMANTIC_PAIR_THRESHOLD
                        and (first, second) not in findings
                        and first_text.casefold() != second_text.casefold()
                    ):
                        findings[(first, second)] = SimilarityFinding(
                            first_line=first,
                            second_line=second,
                            score=round(score, 4),
                            method="semantic",
                            opposite_meaning_risk=negation_mismatch(first_text, second_text),
                        )
    return sorted(findings.values(), key=lambda f: (f.first_line, f.second_line))


def _relevance(text: str) -> RelevanceAnalysis | None:
    """BM25 relevance of each sentence to the instruction (advisory, never removes)."""
    report = analyze_relevance(text, settings.semantic_relevance_threshold)
    if report is None:
        return None
    return RelevanceAnalysis(
        instruction=report.instruction,
        method=report.method,
        sentences=[
            SentenceRelevance(
                line=s.line,
                text=s.text,
                role=s.role,
                reason=s.reason,
                bm25_score=s.bm25_score,
                semantic_score=s.semantic_score,
            )
            for s in report.sentences
        ],
        low_relevance_count=len(report.low_relevance),
    )


def analyze_prompt(request: OptimizationRequest) -> OptimizationResponse:
    """Compress the prompt, then keep the result only if tokens actually went down."""
    original_tokens = count_tokens(request.prompt, request.model)
    compressed = compress(request.prompt, request.level)
    candidate = compressed.text
    candidate_tokens = (
        count_tokens(candidate, request.model) if candidate != request.prompt else original_tokens
    )

    warnings = [
        "Rule-based compression: review the result; meaning is not verified automatically.",
        "Code blocks, inline code and code-like lines were left untouched.",
    ]
    changes = [
        AppliedChange(rule=rule, description=RULE_DESCRIPTIONS[rule], count=count)
        for rule, count in compressed.changes.most_common()
        if count > 0
    ]
    removed_lines = compressed.removed_lines

    # A compression must never increase the token count.
    if candidate_tokens >= original_tokens:
        if candidate != request.prompt:
            warnings.append("The edits did not save tokens, so the original was kept.")
        candidate, candidate_tokens, changes, removed_lines = (
            request.prompt,
            original_tokens,
            [],
            0,
        )

    if not changes:
        warnings.append(
            "Nothing safe to remove at this level. Try 'aggressive', or review the "
            "similar-line hints below."
        )

    # Opt-in: ask for a concise answer. Added after the compression guard on purpose:
    # it spends a few input tokens to save many (pricier) output tokens.
    instruction_added, instruction_tokens = False, 0
    if request.concise_answer:
        with_instruction, instruction_added = add_concise_instruction(candidate)
        if instruction_added:
            new_tokens = count_tokens(with_instruction, request.model)
            instruction_tokens = new_tokens - candidate_tokens
            candidate, candidate_tokens = with_instruction, new_tokens
            changes.append(
                AppliedChange(
                    rule="concise_instruction",
                    description=(
                        "Asked for a concise answer "
                        f"(+{instruction_tokens} prompt tokens, usually a much shorter answer)"
                    ),
                    count=1,
                )
            )
        else:
            warnings.append(
                "Your prompt already sets a length or format, so no concise-answer "
                "instruction was added."
            )

    saved = original_tokens - candidate_tokens
    return OptimizationResponse(
        original_text=request.prompt,
        optimized_text=candidate,
        original_tokens=original_tokens,
        optimized_tokens=candidate_tokens,
        saved_tokens=saved,
        reduction_percentage=percentage(saved, original_tokens),
        removed_lines=removed_lines,
        model=request.model,
        level=request.level,
        strategy=f"haco_compression_{request.level}" + ("_concise" if instruction_added else ""),
        changes=changes,
        concise_instruction_added=instruction_added,
        concise_instruction_tokens=instruction_tokens,
        warnings=warnings,
        # Line numbers refer to the returned optimized text.
        similarity_matches=_similar_lines(candidate),
        relevance=_relevance(candidate),
    )
