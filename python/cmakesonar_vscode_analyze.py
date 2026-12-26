import argparse
import io
import json
import os
import traceback
from typing import Any
from contextlib import redirect_stdout

from cmakesonar import (
    abstract_syntax_tree_builder,
    cmake_parser,
    constraint_generator,
    control_flow_graph_builder,
    type_analyzer,
    utils,
)
from cmakesonar.models import CMakeError, CMakeWarning, Issue


def _resolve_issue_file(issue_key: str, input_file: str) -> str:
    if issue_key == "default":
        return input_file
    if os.path.isdir(issue_key):
        return os.path.join(issue_key, "CMakeLists.txt")
    return issue_key


def _severity(issue: Issue) -> str:
    if isinstance(issue, CMakeError):
        return "error"
    if isinstance(issue, CMakeWarning):
        return "warning"
    return "warning"


def analyze_file(input_file: str) -> dict[str, Any]:
    with redirect_stdout(io.StringIO()):
        input_file = os.path.abspath(input_file)

        if not os.path.exists(input_file):
            return {"diagnostics": [], "error": f"File not found: {input_file}"}

        with open(input_file, "r", encoding="utf-8", errors="ignore") as f:
            src = utils.normalize_cmake_code(f.read())

        issues: dict[str, list[Issue]] = {}
        parse_path: str | None = None
        if os.path.basename(input_file).lower() == "cmakelists.txt":
            parse_path = os.path.dirname(input_file)

        comp_unit, _tokens = cmake_parser.parse_cmake(src, issues=issues, path=parse_path)
        root_block = abstract_syntax_tree_builder.build_abstract_syntax_tree(
            comp_unit, issues=issues
        )
        cfg = control_flow_graph_builder.build_control_flow_graph(
            root_block,
            issues=issues,
            root_dir=parse_path if parse_path else "default",
        )
        constraints = constraint_generator.generate_constraints(cfg, issues=issues)
        _ = type_analyzer.analyze_types(cfg, constraints, issues=issues)

        source_cache: dict[str, str] = {}
        diagnostics: list[dict[str, Any]] = []

        for issue_key, issue_list in issues.items():
            issue_file = os.path.abspath(_resolve_issue_file(issue_key, input_file))
            if issue_file not in source_cache:
                if not os.path.exists(issue_file):
                    continue
                with open(issue_file, "r", encoding="utf-8", errors="ignore") as f:
                    source_cache[issue_file] = utils.normalize_cmake_code(f.read())

            file_src = source_cache[issue_file]

            for issue in issue_list:
                start_coords, end_coords = utils.get_span_coordinates(file_src, issue.span)
                diagnostics.append(
                    {
                        "file": issue_file,
                        "startLine": max(1, start_coords.line),
                        "startCol": max(1, start_coords.col),
                        "endLine": max(1, end_coords.line),
                        "endCol": max(1, end_coords.col),
                        "severity": _severity(issue),
                        "message": issue.message,
                        "rule": issue.display_name,
                    }
                )

        return {"diagnostics": diagnostics}


def main() -> int:
    parser = argparse.ArgumentParser(description="CMakeSonar diagnostics JSON bridge")
    parser.add_argument("--file", required=True, help="Path to CMake file")
    args = parser.parse_args()

    try:
        result = analyze_file(args.file)
        print(json.dumps(result, ensure_ascii=False))
        return 0 if "error" not in result else 1
    except Exception as ex:
        print(
            json.dumps(
                {
                    "diagnostics": [],
                    "error": str(ex),
                    "traceback": traceback.format_exc(),
                },
                ensure_ascii=False,
            )
        )
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
