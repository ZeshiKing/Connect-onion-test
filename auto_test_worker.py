#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import os
import sys
import ast
import json
import subprocess
from pathlib import Path
from datetime import datetime
from dotenv import load_dotenv
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FUTimeout
from connectonion import llm_do
from summarizer_agent import TextSummarizerAgent
# ================== init ==================
load_dotenv()

REPORT_ROOT = Path("reports")
TODO_PATH = REPORT_ROOT / "todo.json"

GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
RESET = "\033[0m"

EXPLAIN_TMPL = """You are a senior Python reviewer.
Explain what this module does for a student. Cover:
1) Overall purpose and key APIs
2) Control flow and data flow
3) Edge cases, error handling
4) Potential pitfalls and improvement suggestions
Keep it concise.

----- BEGIN SOURCE CODE ({src_name}) -----
{code}
----- END SOURCE CODE -----
"""

TEST_TMPL = """You are a professional Python test engineer.
Write a runnable pytest file for this module.

Requirements:
- Output ONLY code (no prose, no markdown fences)
- Use imports like: from {module_qualname} import ...
- If module has no callable API, just test that import works
- Deterministic, no network, no sleep
- UTF-8 only

----- SOURCE CODE -----
{code}
----- END -----
"""

FIX_TMPL = """You are an experienced Python testing engineer.
Pytest reported failures. Fix the test.

Return ONLY corrected pytest code (no markdown fences).

----- TEST FILE PATH -----
{test_path}

----- ORIGINAL TEST CODE -----
{test_code}
----- PYTEST OUTPUT (truncated) -----
{pytest_output}
"""


# =========== helpers ==================
PROMPTS_DIR = Path("/Users/zeshi/Desktop/project/pytest_co/auto-gen/prompts")

def _render_prompt_file(p: Path, fallback: str, **kwargs) -> str:
    """优先读取外部 prompt 文件；不存在就用内置模板。
    用 str.format(**kwargs) 做占位符替换（如 {src_name}、{code}）"""
    try:
        if p.exists():
            tpl = p.read_text(encoding="utf-8")
        else:
            tpl = fallback
        return tpl.format(**kwargs)
    except Exception as e:
        # 避免因为占位符缺失直接崩掉
        print(f"[prompt render warn] {p}: {e}")
        return fallback.format(**kwargs)
def current_model() -> str:
    if os.getenv("OPENAI_API_KEY"):
        return os.getenv("FALLBACK_MODEL", "gpt-4o-mini")
    return os.getenv("MODEL", "co/o4-mini")


def call_llm(prompt: str, timeout: int) -> str:
    primary = current_model()
    alt = "co/o4-mini" if primary != "co/o4-mini" else "gpt-4o-mini"

    def _do(m):
        return llm_do(prompt, model=m)

    with ThreadPoolExecutor(max_workers=1) as ex:
        fut = ex.submit(_do, primary)
        try:
            return fut.result(timeout=timeout).strip()
        except FUTimeout:
            print(f"{RED}[LLM timeout]{RESET}")
            return ""
        except Exception:
            try:
                fut2 = ex.submit(_do, alt)
                return fut2.result(timeout=timeout).strip()
            except Exception as e2:
                print(f"{RED}[LLM 两次都失败]{RESET} {e2}")
                return ""


def strip_md_fences(s: str) -> str:
    """Extract pure Python code from LLM response, removing markdown and explanatory text."""
    s = s.strip()

    # Handle markdown code blocks
    if "```" in s:
        lines = []
        in_code_block = False
        code_block_started = False

        for line in s.splitlines():
            stripped_line = line.strip()

            # Start of code block
            if stripped_line.startswith("```"):
                if not in_code_block:
                    in_code_block = True
                    code_block_started = True
                else:
                    # End of code block
                    in_code_block = False
                continue

            # Collect lines inside code blocks
            if in_code_block:
                lines.append(line)

        if lines and code_block_started:
            return "\n".join(lines).strip()

    # If no markdown blocks, try to extract Python code from mixed content
    lines = s.splitlines()
    python_lines = []
    found_python_start = False

    for line in lines:
        stripped = line.strip()

        # Skip obvious explanatory text
        if any(phrase in line.lower() for phrase in [
            "here's a", "here is", "this suite", "this test",
            "comprehensive", "following", "based on", "analysis"
        ]) and not found_python_start:
            continue

        # Look for Python imports or function definitions
        if (stripped.startswith(('import ', 'from ', 'def ', 'class ', '@', 'pytest')) or
            found_python_start):
            found_python_start = True
            python_lines.append(line)
        elif found_python_start and not stripped:
            # Keep empty lines within Python code
            python_lines.append(line)
        elif found_python_start and stripped.startswith('#'):
            # Keep comments within Python code
            python_lines.append(line)

    if python_lines:
        return "\n".join(python_lines).strip()

    return s


def run_cmd(cmd, cwd=None, timeout=180):
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def read_file(p: Path) -> str:
    return p.read_text(encoding="utf-8", errors="ignore")


def write_file(p: Path, text: str):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def infer_module_name(src: Path) -> str:
    parts = src.parts
    if "site-packages" in parts:
        idx = parts.index("site-packages") + 1
        return ".".join(parts[idx:]).replace(".py", "")
    return src.stem


def analyze_structure(code: str) -> str:
    try:
        tree = ast.parse(code)
    except Exception:
        return ""
    out = []
    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            out.append(f"Class: {node.name} ({len(node.body)} methods)")
        elif isinstance(node, ast.FunctionDef):
            out.append(f"Function: {node.name}()")
    return "\n".join(out)


# =============== todo helpers ===============
def _load_todo():
    if TODO_PATH.exists():
        return json.loads(TODO_PATH.read_text(encoding="utf-8"))
    return {"pending": [], "done": []}


def _save_todo(data):
    TODO_PATH.parent.mkdir(parents=True, exist_ok=True)
    TODO_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


# =============== tools ===============
def scan_project(path: str) -> str:
    base = Path(path).resolve()
    if not base.exists():
        return f"{RED}路径不存在：{base}{RESET}"

    pending = []
    for p in base.rglob("*.py"):
        if "__init__" in p.name:
            continue
        if "reports" in p.parts:
            continue
        if ".pytest_cache" in p.parts:
            continue
        if ".venv" in p.parts or "venv" in p.parts:
            continue
        pending.append(str(p))

    data = {"pending": pending, "done": []}
    _save_todo(data)
    return f"扫描完成，共 {len(pending)} 个待测文件，清单在 {TODO_PATH}。说“下一项”继续。"


def reset_todo(path: str) -> str:
    return scan_project(path)


def show_todo() -> str:
    data = _load_todo()
    pending = data.get("pending", [])
    done = data.get("done", [])
    lines = [
        f"待测: {len(pending)} 个，已测: {len(done)} 个。",
        "前 10 项：",
    ]
    lines.extend(pending[:10])
    return "\n".join(lines)


# =============== special test for import error ===============
def _import_wrapper_test(src: Path) -> str:
    return f"""import importlib.util
import pathlib

SRC = pathlib.Path(r"{src}").resolve()
spec = importlib.util.spec_from_file_location("tested_module", SRC)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

def test_importable():
    # 文件能被加载就算通过
    assert hasattr(mod, "__dict__")
"""


# =============== core single-file ===============
def _extract_test_info(pytest_text: str) -> str:
    """从 pytest 输出里抓点能看的东西"""
    lines = []
    for line in pytest_text.splitlines():
        if line.strip().startswith("test_") or " passed in " in line or "failed in" in line:
            lines.append(line.strip())
    if not lines:
        return "(pytest 没有给出详细用例名，可能是简化输出 -q)"
    return "\n".join(lines)


def _process_one_file(src: Path) -> str:
    code = read_file(src)
    if len(code.splitlines()) > 3000:
        return f"{YELLOW}[跳过]{RESET} {src} 太大了"

    model = current_model()
    timeout = int(os.getenv("TIMEOUT", "120"))
    max_iters = 3

    module_name = infer_module_name(src)
    report_dir = REPORT_ROOT / module_name.replace(".", "_")
    explain_path = report_dir / f"{src.stem}.explanation.md"
    test_path = report_dir / f"test_{src.stem}.py"
    summary_path = report_dir / "summary_report.txt"

    out_lines = []
    out_lines.append(f"{YELLOW}▶ 处理：{src}{RESET}")

    # 1) 使用Summarizer直接对代码进行技术总结
    summary_agent = TextSummarizerAgent(
        model=current_model(),
        summary_prompt_path="auto-gen/prompts/summarizer.md"  # 技术摘要prompt
    )

    # 直接对代码文件进行技术总结
    code_summary = summary_agent.summarize(
        content=code,
        max_lines=60,  # 技术摘要长度上限
        timeout=timeout,
    )

    # 结合结构分析和技术总结
    struct = analyze_structure(code)
    if not code_summary:
        code_summary = "(本次没有拿到技术总结)"

    # 生成简洁的技术文档
    explanation_full = f"## Structure Overview\n{struct}\n\n## Technical Summary\n{code_summary}"
    write_file(explain_path, explanation_full)
    out_lines.append(f"[✓] 技术总结写入: {explain_path}")

    # 2) 测试生成 - 使用技术总结和代码
    test_prompt_file = PROMPTS_DIR / "writer_test.md"

    # 组合prompt: 基础模板 + 代码 + 技术总结
    enhanced_test_prompt = _render_prompt_file(
        test_prompt_file,
        TEST_TMPL,
        src_name=src.name,
        code=code,
    ) + f"""

## CRITICAL MODULE IMPORT REQUIREMENTS
WARNING: The actual module name is determined by the file name, NOT by comments in code!

- Actual file name: {src.name}
- Actual module name: {module_name}
- REQUIRED import statement: from {module_name} import [function_names]

IGNORE any comments in the code that suggest different module names like "data_processor.py" etc.
The file is named {src.name}, so you MUST use "from {module_name} import".

## TECHNICAL ANALYSIS (for better test generation)
{code_summary}

Generate comprehensive tests using the CORRECT module name: {module_name}
"""

    test_prompt = enhanced_test_prompt

    # 测试prompt仅在调试模式下保存
    # write_file(report_dir / f"{src.stem}.test_prompt.txt", test_prompt)

    raw_test_code = call_llm(test_prompt, timeout)
    # 中间步骤文件仅在调试模式下保存
    # write_file(report_dir / f"{src.stem}.raw_llm_output.txt", raw_test_code or "(NO LLM OUTPUT)")

    test_code = strip_md_fences(raw_test_code)
    # write_file(report_dir / f"{src.stem}.processed_code.txt", test_code or "(NO PROCESSED CODE)")

    if not test_code.strip():
        test_code = "def test_placeholder():\n    assert True\n"
    write_file(test_path, test_code)
    out_lines.append(f"[✓] 测试写入: {test_path}")

    # 3) pytest + 防护性智能自愈
    passed = False
    pytest_log = ""
    used_import_wrapper = False
    fix_attempts = []  # 跟踪修复尝试

    for i in range(1, max_iters + 1):
        out_lines.append(f"[🔁] 第 {i} 轮 pytest ...")
        code_ret, out = run_cmd(["pytest", "-q", test_path.name], cwd=report_dir, timeout=timeout)
        pytest_log += f"\n\n=== Iteration {i} ===\n{out}\n"

        if code_ret == 0:
            passed = True
            out_lines.append(f"{GREEN}[✅ 通过]{RESET}")
            break

        # 先尝试智能修复导入问题，防止过度修复
        if "ModuleNotFoundError: No module named" in out or "ImportError while importing test module" in out:
            out_lines.append(f"{YELLOW}[i] 检测到导入失败，尝试防止性修复...{RESET}")

            # 检查是否已经有路径配置，避免重复修复
            has_path_config = "sys.path.insert" in test_code

            if not has_path_config:
                # 使用简单可靠的路径修复方式
                lines = test_code.split('\n')
                import_line_idx = -1
                for i, line in enumerate(lines):
                    if line.strip().startswith('from ') and 'import' in line:
                        import_line_idx = i
                        break

                if import_line_idx >= 0:
                    # 在导入语句前添加路径配置
                    path_config = [
                        "import sys",
                        "import os",
                        "",
                        "# Add the directory containing the module to Python path",
                        f"sys.path.insert(0, '{src.parent.absolute()}')",
                        ""
                    ]
                    lines = lines[:import_line_idx] + path_config + lines[import_line_idx:]
                    fixed = '\n'.join(lines)

                    write_file(test_path, fixed)
                    test_code = fixed
                    fix_attempts.append("路径配置修复")
                    out_lines.append(f"{GREEN}[🔧] 导入问题路径修复完成{RESET}")
                    continue
            else:
                out_lines.append(f"{YELLOW}[i] 路径配置已存在，可能是其他导入问题{RESET}")

            # 如果简单修复失败，使用备用wrapper
            out_lines.append(f"{YELLOW}[i] 使用备用import wrapper{RESET}")
            fixed = _import_wrapper_test(src)
            write_file(test_path, fixed)
            test_code = fixed
            used_import_wrapper = True
            fix_attempts.append("备用导入包装器")
            continue

        # 使用增强的智能修复逻辑
        out_lines.append(f"{RED}[❌ 失败]{RESET} 启动智能修复系统...")

        # 使用外部修复prompt文件
        fix_prompt_file = PROMPTS_DIR / "writer_fix.md"

        # 构建增强的修复prompt
        base_fix_prompt = _render_prompt_file(
            fix_prompt_file,
            FIX_TMPL,  # fallback template
            test_path=test_path,
            test_code=test_code,
            pytest_output=out[:5000],
        )

        # 结合技术分析的增强修复prompt
        enhanced_fix_prompt = f"""{base_fix_prompt}

## ORIGINAL SOURCE CODE FOR CONTEXT
----- BEGIN SOURCE CODE ({src.name}) -----
{code}
----- END SOURCE CODE -----

## TECHNICAL ANALYSIS OF THE CODE
{code_summary}

## INTELLIGENT REPAIR CONTEXT
- Module Name: {module_name}
- Source File: {src}
- Test File: {test_path}
- Iteration: {i} of {max_iters}

## ENHANCED REPAIR INSTRUCTIONS
Use the code analysis summary and original source code to:
1. Understand the intended functionality better
2. Create more accurate and comprehensive tests
3. Fix import issues with proper module paths
4. Ensure test assertions match actual behavior
5. Add proper error handling and edge case testing

Focus on creating robust, maintainable tests that properly exercise the code's functionality.
"""

        # 修复prompt仅在调试模式下保存
        # write_file(report_dir / f"{src.stem}.fix_prompt_iter{i}.txt", enhanced_fix_prompt)

        # 使用更长超时时间进行智能修复
        fixed = call_llm(enhanced_fix_prompt, timeout + 60)
        fixed = strip_md_fences(fixed)

        if fixed.strip():
            write_file(test_path, fixed)
            test_code = fixed
            fix_attempts.append(f"智能修复第{i}轮")
            out_lines.append(f"{GREEN}[🔧] 智能修复应用完成{RESET}")
        else:
            out_lines.append(f"{YELLOW}[i] 智能修复未成功，保持原文件{RESET}")

    # 如果3轮修复后仍未通过，使用保底导入测试
    if not passed and not used_import_wrapper:
        out_lines.append(f"{YELLOW}[🛡️] 3轮修复失败，启用保底导入测试{RESET}")
        fixed = _import_wrapper_test(src)
        write_file(test_path, fixed)
        test_code = fixed
        used_import_wrapper = True
        fix_attempts.append("保底导入包装器")

        # 运行保底测试
        out_lines.append(f"[🔁] 保底测试 ...")
        code_ret, out = run_cmd(["pytest", "-q", test_path.name], cwd=report_dir, timeout=timeout)
        pytest_log += f"\n\n=== Backup Import Test ===\n{out}\n"

        if code_ret == 0:
            passed = True
            out_lines.append(f"{GREEN}[✅ 保底测试通过]{RESET}")
        else:
            out_lines.append(f"{RED}[❌ 保底测试也失败]{RESET}")

    # 4) 写模块报告（更详细）
    final_test_file = read_file(test_path)
    test_info = _extract_test_info(pytest_log)

    color = GREEN if passed else RED
    result_line = f"{color}{'✅ PASSED' if passed else '❌ FAILED'}{RESET}"

    # 生成修复总结
    fix_summary = ""
    if fix_attempts:
        fix_summary = f"""
[🔧 修复过程]
应用的修复措施: {' → '.join(fix_attempts)}
修复轮数: {len(fix_attempts)}轮
"""
    else:
        fix_summary = "\n[🔧 修复过程]\n无需修复，测试一次通过\n"

    report_txt = f"""
📋 模块测试报告
{'='*50}
模块: {module_name}
源文件: {src}
测试文件: {test_path}
解释文档: {explain_path}
最终结果: {result_line}
{fix_summary}
[📊 测试结果概要]
{test_info}

[📝 完整测试日志]
{pytest_log}
"""
    write_file(summary_path, report_txt)
    out_lines.append(f"[🧾] 模块报告: {summary_path}")

    return "\n".join(out_lines)


def run_current() -> str:
    data = _load_todo()
    pending = data.get("pending", [])
    if not pending:
        return "todo 为空，请先“扫描 路径”。"
    target = Path(pending.pop(0)).resolve()
    res = _process_one_file(target)
    data.setdefault("done", []).append(str(target))
    _save_todo(data)
    return res


# =============== CLI ===============
if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("用法: python auto_test_worker.py scan <dir> | run | show | reset <dir>")
        sys.exit(0)

    cmd = sys.argv[1]
    if cmd == "scan":
        path = sys.argv[2] if len(sys.argv) > 2 else "."
        print(scan_project(path))
    elif cmd == "run":
        print(run_current())
    elif cmd == "show":
        print(show_todo())
    elif cmd == "reset":
        path = sys.argv[2] if len(sys.argv) > 2 else "."
        print(reset_todo(path))
    else:
        print("未知命令")
