#!/usr/bin/env python3
# main.py - USSR年号言語 CLI
# 使い方: python main.py run program.ussr [input]
#         python main.py lex program.ussr     # トークン表示
#         python main.py parse program.ussr   # 命令列表示

import sys
from lexer import tokenize, LexError
from parser_postfix import parse_file, ParseError
from vm import VM, VMError


def cmd_run(path, input_data=""):
    try:
        code, labels, positions = parse_file(path)
    except ParseError as e:
        print(e.format(), file=sys.stderr)
        return 1
    except VMError as e:
        print(e.format(), file=sys.stderr)
        return 1
    vm = VM(code, labels, input_data, positions)
    try:
        vm.run()
    except VMError as e:
        print(e.format(), file=sys.stderr)
        return 1
    sys.stdout.write(vm.get_output())
    return 0


def cmd_lex(path):
    src = open(path, encoding="utf-8").read()
    try:
        toks = tokenize(src)
    except LexError as e:
        print(e.format(), file=sys.stderr)
        return 1
    for t in toks:
        if t.kind == "LEADER":
            L, count = t.value
            year = L["start"] + count - 1
            print(f"{t.line}:{t.col}  LEADER  {L['name']}×{count} (年{year})")
        elif t.kind == "EOF":
            print(f"{t.line}:{t.col}  EOF")
        else:
            print(f"{t.line}:{t.col}  {t.kind}  {t.value!r}")
    return 0


def cmd_parse(path):
    try:
        code, labels = parse_file(path)
    except (ParseError, VMError) as e:
        print(e.format(), file=sys.stderr)
        return 1
    for i, elem in enumerate(code):
        print(f"{i:4d}  {elem!r}")
    return 0


def main():
    if len(sys.argv) < 3:
        print("usage: python main.py <run|lex|parse> <file.ussr> [input]",
              file=sys.stderr)
        return 1
    cmd = sys.argv[1]
    path = sys.argv[2]
    if cmd == "run":
        inp = sys.argv[3] if len(sys.argv) > 3 else ""
        return cmd_run(path, inp)
    elif cmd == "lex":
        return cmd_lex(path)
    elif cmd == "parse":
        return cmd_parse(path)
    else:
        print(f"未知のコマンド: {cmd}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())