#!/usr/bin/env python3
# sugar_main.py - 中置糖衣版 CLI
# 使い方: python sugar_main.py run program.ussr [input]

import sys
from sugar_lexer import tokenize, SugarLexError
from sugar_parser import Parser, ParseError
from sugar_expander import Expander
from vm import VM, VMError


def run_file(path, input_data=""):
    src = open(path, encoding="utf-8").read()
    try:
        tokens = tokenize(src)
    except SugarLexError as e:
        print(e.format(), file=sys.stderr)
        return 1
    try:
        parser = Parser(tokens)
        ast = parser.parse_program()
    except ParseError as e:
        print(e.format(), file=sys.stderr)
        return 1
    try:
        expander = Expander()
        code, labels = expander.expand_program(ast)
        for i, c in enumerate(code):
            print(f"{i:4d}: {c!r}")
    except VMError as e:
        print(e.format(), file=sys.stderr)
        return 1
    vm = VM(code, labels, input_data)
    try:
        vm.run()
    except VMError as e:
        print(e.format(), file=sys.stderr)
        return 1
    sys.stdout.write(vm.get_output())
    return 0


def main():
    if len(sys.argv) < 3:
        print("usage: python sugar_main.py run <file.ussr> [input]", file=sys.stderr)
        return 1
    cmd = sys.argv[1]
    path = sys.argv[2]
    inp = sys.argv[3] if len(sys.argv) > 3 else ""
    if cmd == "run":
        return run_file(path, inp)
    print(f"未知のコマンド: {cmd}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())