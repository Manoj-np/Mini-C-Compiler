"""Three-Address Code / Quadruple optimizer.

Passes:
  1. Basic-block splitting (at Label, if, and goto boundaries)
  2. Constant folding, constant/copy propagation, and algebraic simplification
     (within each basic block, using safe operator dispatch instead of eval)
  3. Dead code elimination via iterative backward liveness analysis over the CFG
"""

import argparse
import re
from typing import Dict, List, Optional, Set, Tuple

Quad = List[str]  # [op, arg1, arg2, res]

NULL_TOKENS = {"NULL", "(null)", "null"}
TEMP_PATTERN = re.compile(r"^T\d+$")
BINARY_OPS = {
    "+", "-", "*", "/", "%",
    "&", "|", "^",
    "==", "!=", "<", "<=", ">", ">=",
}


def is_null(token: str) -> bool:
    return token in NULL_TOKENS


def is_temp(name: str) -> bool:
    return bool(TEMP_PATTERN.match(name))


def parse_int(token: str) -> Optional[int]:
    if is_null(token):
        return None
    try:
        return int(token)
    except ValueError:
        return None


def is_variable(token: str) -> bool:
    return not is_null(token) and parse_int(token) is None


def eval_binary(op: str, left: int, right: int) -> Optional[int]:
    if op == "+":
        return left + right
    if op == "-":
        return left - right
    if op == "*":
        return left * right
    if op == "/":
        if right == 0:
            return None
        return int(left / right)  # C-style truncation toward zero
    if op == "%":
        if right == 0:
            return None
        return left - int(left / right) * right
    if op == "&":
        return left & right
    if op == "|":
        return left | right
    if op == "^":
        return left ^ right
    if op == "==":
        return 1 if left == right else 0
    if op == "!=":
        return 1 if left != right else 0
    if op == "<":
        return 1 if left < right else 0
    if op == "<=":
        return 1 if left <= right else 0
    if op == ">":
        return 1 if left > right else 0
    if op == ">=":
        return 1 if left >= right else 0
    return None


def read_quadruples(path: str) -> List[Quad]:
    quads: List[Quad] = []
    with open(path, "r", encoding="utf-8") as fin:
        for line_no, raw in enumerate(fin, start=1):
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split()
            if len(parts) != 4:
                raise ValueError(
                    f"Line {line_no}: expected 4 quadruple fields, got {len(parts)}: {line!r}"
                )
            op, arg1, arg2, res = parts
            if is_null(arg1):
                arg1 = "NULL"
            if is_null(arg2):
                arg2 = "NULL"
            quads.append([op, arg1, arg2, res])
    return quads


def write_quadruples(path: str, quads: List[Quad]) -> None:
    with open(path, "w", encoding="utf-8") as fout:
        for op, arg1, arg2, res in quads:
            fout.write(f"{op} {arg1} {arg2} {res}\n")


def split_basic_blocks(quads: List[Quad]) -> List[List[Quad]]:
    blocks: List[List[Quad]] = []
    current: List[Quad] = []
    for quad in quads:
        op = quad[0].lower()
        if op == "label" and current:
            blocks.append(current)
            current = []
        current.append(quad)
        if op in ("if", "goto"):
            blocks.append(current)
            current = []
    if current:
        blocks.append(current)
    return blocks


def optimize_block(block: List[Quad]) -> List[Quad]:
    constants: Dict[str, str] = {}
    copies: Dict[str, str] = {}
    result: List[Quad] = []

    def resolve(token: str) -> str:
        if not is_variable(token):
            return token
        seen: Set[str] = set()
        curr = token
        while curr not in seen:
            seen.add(curr)
            if curr in constants:
                return constants[curr]
            if curr in copies:
                curr = copies[curr]
            else:
                break
        return curr

    def invalidate(var: str) -> None:
        constants.pop(var, None)
        copies.pop(var, None)
        stale_keys = [k for k, v in copies.items() if v == var]
        for key in stale_keys:
            copies.pop(key, None)

    def emit_assignment(target: str, value: str) -> None:
        if target == value:
            return
        invalidate(target)
        if parse_int(value) is not None:
            constants[target] = value
        elif is_variable(value):
            copies[target] = value
        result.append(["=", value, "NULL", target])

    for op, arg1, arg2, res in block:
        low_op = op.lower()

        if low_op in ("label", "goto"):
            result.append([op, arg1, arg2, res])
            continue

        if low_op == "if":
            result.append([op, resolve(arg1), "NULL", res])
            continue

        if low_op == "not":
            r1 = resolve(arg1)
            v1 = parse_int(r1)
            if v1 is not None:
                emit_assignment(res, "1" if v1 == 0 else "0")
            else:
                invalidate(res)
                result.append([op, r1, "NULL", res])
            continue

        if op == "=":
            emit_assignment(res, resolve(arg1))
            continue

        if op in BINARY_OPS:
            r1 = resolve(arg1)
            r2 = resolve(arg2)
            v1 = parse_int(r1)
            v2 = parse_int(r2)

            if v1 is not None and v2 is not None:
                folded = eval_binary(op, v1, v2)
                if folded is not None:
                    emit_assignment(res, str(folded))
                    continue

            # Algebraic identities
            if op == "+" and r2 == "0":
                emit_assignment(res, r1)
                continue
            if op == "+" and r1 == "0":
                emit_assignment(res, r2)
                continue
            if op == "-" and r2 == "0":
                emit_assignment(res, r1)
                continue
            if op == "-" and r1 == r2:
                emit_assignment(res, "0")
                continue
            if op == "*" and (r1 == "0" or r2 == "0"):
                emit_assignment(res, "0")
                continue
            if op == "*" and r2 == "1":
                emit_assignment(res, r1)
                continue
            if op == "*" and r1 == "1":
                emit_assignment(res, r2)
                continue
            if op == "/" and r2 == "1":
                emit_assignment(res, r1)
                continue

            invalidate(res)
            result.append([op, r1, r2, res])
            continue

        result.append([op, arg1, arg2, res])

    return result


def build_cfg(blocks: List[List[Quad]]) -> List[Set[int]]:
    label_to_block: Dict[str, int] = {}
    for idx, block in enumerate(blocks):
        if block and block[0][0].lower() == "label":
            label_to_block[block[0][3]] = idx

    succ: List[Set[int]] = []
    for idx, block in enumerate(blocks):
        targets: Set[int] = set()
        if not block:
            succ.append(targets)
            continue
        last_op, _, _, last_res = block[-1]
        low_op = last_op.lower()
        if low_op == "goto":
            if last_res in label_to_block:
                targets.add(label_to_block[last_res])
        elif low_op == "if":
            if idx + 1 < len(blocks):
                targets.add(idx + 1)
            if last_res in label_to_block:
                targets.add(label_to_block[last_res])
        else:
            if idx + 1 < len(blocks):
                targets.add(idx + 1)
        succ.append(targets)
    return succ


def eliminate_dead_code(blocks: List[List[Quad]]) -> Tuple[List[List[Quad]], int]:
    if not blocks:
        return [], 0

    succ = build_cfg(blocks)
    n = len(blocks)

    # Collect user variables conservatively treated as live at program exit.
    live_at_exit: Set[str] = set()
    use_sets: List[Set[str]] = []
    def_sets: List[Set[str]] = []

    for block in blocks:
        used: Set[str] = set()
        defined: Set[str] = set()
        for op, arg1, arg2, res in block:
            low_op = op.lower()
            if low_op in ("label", "goto"):
                continue
            if low_op == "if":
                if is_variable(arg1):
                    if arg1 not in defined:
                        used.add(arg1)
                    if not is_temp(arg1):
                        live_at_exit.add(arg1)
                continue
            for src in (arg1, arg2):
                if is_variable(src):
                    if src not in defined:
                        used.add(src)
                    if not is_temp(src):
                        live_at_exit.add(src)
            if is_variable(res):
                defined.add(res)
                if not is_temp(res):
                    live_at_exit.add(res)
        use_sets.append(used)
        def_sets.append(defined)

    live_in: List[Set[str]] = [set() for _ in range(n)]
    live_out: List[Set[str]] = [set() for _ in range(n)]

    changed = True
    while changed:
        changed = False
        for i in range(n - 1, -1, -1):
            new_out: Set[str] = set()
            if succ[i]:
                for s in succ[i]:
                    new_out.update(live_in[s])
            else:
                new_out.update(live_at_exit)
            new_in = use_sets[i] | (new_out - def_sets[i])
            if new_out != live_out[i] or new_in != live_in[i]:
                live_out[i] = new_out
                live_in[i] = new_in
                changed = True

    cleaned_blocks: List[List[Quad]] = []
    removed = 0
    for i, block in enumerate(blocks):
        live = set(live_out[i])
        kept: List[Quad] = []
        for quad in reversed(block):
            op, arg1, arg2, res = quad
            low_op = op.lower()
            if low_op in ("label", "goto"):
                kept.append(quad)
            elif low_op == "if":
                kept.append(quad)
                if is_variable(arg1):
                    live.add(arg1)
            elif res in live or not is_variable(res):
                kept.append(quad)
                live.discard(res)
                for src in (arg1, arg2):
                    if is_variable(src):
                        live.add(src)
            else:
                removed += 1
        kept.reverse()
        cleaned_blocks.append(kept)

    return cleaned_blocks, removed


def format_tac(quad: Quad) -> str:
    op, arg1, arg2, res = quad
    low_op = op.lower()
    if op == "=":
        return f"{res} = {arg1}"
    if op in BINARY_OPS:
        return f"{res} = {arg1} {op} {arg2}"
    if low_op == "not":
        return f"{res} = not {arg1}"
    if low_op == "if":
        return f"if {arg1} goto {res}"
    if low_op == "goto":
        return f"goto {res}"
    if low_op == "label":
        return f"{res}:"
    return f"{op} {arg1} {arg2} {res}"


def print_quads(title: str, quads: List[Quad]) -> None:
    print(title)
    print("-" * len(title))
    for op, arg1, arg2, res in quads:
        print(f"{op:<8} {arg1:<8} {arg2:<8} {res}")
    print()


def print_tac(title: str, quads: List[Quad]) -> None:
    print(title)
    print("-" * len(title))
    for quad in quads:
        print(format_tac(quad))
    print()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Optimize quadruple intermediate code (constant folding, "
                    "propagation, algebraic simplification, dead code elimination)."
    )
    parser.add_argument(
        "-i", "--input", default="inp.txt",
        help="Input quadruple file (default: inp.txt)"
    )
    parser.add_argument(
        "-o", "--output", default="out.txt",
        help="Output optimized quadruple file (default: out.txt)"
    )
    args = parser.parse_args()

    quads = read_quadruples(args.input)
    blocks = split_basic_blocks(quads)

    folded_blocks = [optimize_block(block) for block in blocks]
    folded_quads = [q for block in folded_blocks for q in block]

    optimized_blocks, removed_count = eliminate_dead_code(folded_blocks)
    optimized_quads = [q for block in optimized_blocks for q in block]

    write_quadruples(args.output, optimized_quads)

    print_quads("Quadruples after Constant Folding & Propagation", folded_quads)
    print_tac("Three-Address Code after Constant Folding & Propagation", folded_quads)
    print_tac("Final Optimized Three-Address Code (after Dead Code Elimination)", optimized_quads)
    print(
        f"Summary: {len(quads)} -> {len(optimized_quads)} instructions "
        f"({removed_count} dead instructions removed across {len(blocks)} basic blocks). "
        f"Written to {args.output}."
    )


if __name__ == "__main__":
    main()
