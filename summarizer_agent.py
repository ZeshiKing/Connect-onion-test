# ========= summarizer_agent.py =========
from pathlib import Path
import math
from connectonion import llm_do

DEFAULT_SUMMARY_TMPL = """You are a senior technical summarizer.
Summarize the INPUT for engineers as bullet points:

- Purpose / What it is
- Public API / Inputs / Outputs
- Key logic & data flow
- Edge cases & error handling
- Assumptions & constraints
- Test ideas (normal/edge/error)

Hard rules:
- Factual only (from input)
- Concise but complete; <= {max_lines} lines
- Use UTF-8; no code fences unless essential

----- INPUT -----
{content}
----- END -----
"""

def load_prompt_file(path: Path | None, fallback: str, **kwargs) -> str:
    text = path.read_text(encoding="utf-8") if (path and path.exists()) else fallback
    return text.format(**kwargs)

def _chunk_by_chars(text: str, max_chars: int = 6000):
    # 简单分块（按段落/空行切，尽量不截断句子）
    parts, buf = [], []
    size = 0
    for line in text.splitlines(keepends=True):
        if size + len(line) > max_chars and buf:
            parts.append("".join(buf))
            buf, size = [], 0
        buf.append(line); size += len(line)
    if buf:
        parts.append("".join(buf))
    return parts

class TextSummarizerAgent:
    def __init__(self, model: str = "co/o4-mini", summary_prompt_path: str | None = None):
        self.model = model
        self.prompt_path = Path(summary_prompt_path) if summary_prompt_path else None

    def summarize(self, content: str, max_lines: int = 60, timeout: int = 120) -> str:
        # 1) 如果太长，先分块逐段摘要；再对“段摘要”做二次汇总
        chunks = _chunk_by_chars(content, max_chars=6000)
        partial_summaries = []
        for i, ck in enumerate(chunks, 1):
            prompt = load_prompt_file(
                self.prompt_path, DEFAULT_SUMMARY_TMPL,
                max_lines=max_lines, content=ck
            )
            out = llm_do(prompt, model=self.model, timeout=timeout)  # 若你的 llm_do 不支持 timeout，就去掉
            partial_summaries.append(out.strip())

        if len(partial_summaries) == 1:
            return partial_summaries[0]

        # 2) 二次汇总：把分块摘要合成一个最终摘要
        merged = "\n\n".join(f"[Part {i}]\n{s}" for i, s in enumerate(partial_summaries, 1))
        final_prompt = load_prompt_file(
            self.prompt_path, DEFAULT_SUMMARY_TMPL,
            max_lines=max_lines, content=merged
        )
        return llm_do(final_prompt, model=self.model, timeout=timeout).strip()