#!/usr/bin/env python3
# vm.py - USSR年号言語 プリミティブVM（Phase 2）
# SPEC.md 3章の76命令を実装

from dataclasses import dataclass, field
from typing import Any
import sys

# ===== エラー定義 =====

SERIES_SLOGAN = {
    "lenin":      "お前、白軍だな？",
    "stalin":     "粛清",
    "malenkov":   "（NOPなのでエラーなし）",
    "khrushchev": "お前、スターリン主義者だな？",
    "brezhnev":   "停滞",
    "andropov":   "お前、西側のスパイだな？",
    "chernenko":  "お前、長生きしすぎだ",
    "gorbachev":  "崩壊",
}

SERIES_LABEL = {
    "lenin":      "レーニン",
    "stalin":     "スターリン",
    "malenkov":   "マレンコフ",
    "khrushchev": "フルシチョフ",
    "brezhnev":   "ブレジネフ",
    "andropov":   "アンドロポフ",
    "chernenko":  "チェルネンコ",
    "gorbachev":  "ゴルバチョフ",
}


class VMError(Exception):
    def __init__(self, series, detail):
        self.series = series
        self.detail = detail
        self.pc = None
        self.line = None
        self.col = None
        self.raw = None
        super().__init__(self.format())

    def format(self):
        label = SERIES_LABEL.get(self.series, self.series)
        slogan = SERIES_SLOGAN.get(self.series, "")
        s = f"{label}エラー: {self.detail}, {slogan}"
        if self.line is not None:
            s += f" (行{self.line}, 列{self.col}"
            if self.raw:
                s += f", {self.raw!r}"
            s += ")"
        elif self.pc is not None:
            s += f" (pc={self.pc})"
        return s

# ===== フレーム =====

@dataclass
class Frame:
    locals: dict = field(default_factory=dict)
    return_pc: int = 0


# ===== VM =====

class VM:
    #def __init__(self, code: list[str], labels: dict[str, int],input_data: str = ""):
    def __init__(self, code, labels, input_data="", positions=None):
        self.code = code                 # 命令名のリスト
        self.labels = labels             # ラベル名 → 命令列インデックス
        self.stack: list[Any] = []       # データスタック
        self.tape: list[int] = [0] * 30000
        self.ptr: int = 0
        self.vars: dict[str, Any] = {}   # グローバル変数
        self.frames: list[Frame] = []    # 関数フレーム
        self.pc: int = 0                 # プログラムカウンタ
        self.input_buf: str = input_data
        self.input_pos: int = 0
        self.output: list[str] = []
        self.halted: bool = False
        self.files: dict[int, Any] = {}  # ファイルハンドル
        self.next_fd: int = 3
        self.start_time = None
        self.positions = positions or []
        self.current_pc_for_error = 0  # エラー時の pc

    # --- スタック操作ヘルパ ---
    def push(self, v):
        self.stack.append(v)

    def pop(self, series: str, what: str = "値"):
        if not self.stack:
            raise VMError(series, f"スタックアンダーフロー（{what}をpop）")
        return self.stack.pop()

    def peek(self, depth: int = 0):
        if len(self.stack) <= depth:
            raise VMError("stalin", "スタックアンダーフロー")
        return self.stack[-1 - depth]

    # --- 変数解決 ---
    def get_var(self, name: str):
        if self.frames and name in self.frames[-1].locals:
            return self.frames[-1].locals[name]
        if name in self.vars:
            return self.vars[name]
        raise VMError("khrushchev", f"未定義変数 {name!r}")

    def set_var(self, name: str, value):
        if self.frames:
            self.frames[-1].locals[name] = value
        else:
            self.vars[name] = value

    # --- 実行 ---
    def run(self):
        while not self.halted and 0 <= self.pc < len(self.code):
            self.current_pc_for_error = self.pc
            elem = self.code[self.pc]
            print(f"[DEBUG] pc={self.pc} elem={elem!r} stack={self.stack}", file=sys.stderr)
            self.pc += 1
            try:
                if isinstance(elem, tuple):
                    op, arg = elem[0], elem[1]
                    fn = OPS.get(op)
                    if fn is None:
                        raise VMError("stalin", f"未知の命令 {op!r}")
                    fn(self, arg)
                else:
                    fn = OPS.get(elem)
                    if fn is None:
                        raise VMError("stalin", f"未知の命令 {elem!r}")
                    fn(self)
            except VMError as e:
                # 位置情報を付与
                e.pc = self.current_pc_for_error
                if self.positions and self.current_pc_for_error < len(self.positions):
                    e.line, e.col, e.raw = self.positions[self.current_pc_for_error]
                raise

    # --- 出力を取得 ---
    def get_output(self) -> str:
        return "".join(self.output)


# ===== 命令実装 =====
# 各命令は vm を受け取り、必要なら vm.pc を書き換える。
# エラー時は VMError を投げる。

# ---- レーニン系列（[ ( ]）----

def op_loop_start(vm, arg=None):
    """[ : テープ値が0なら対応する ] へジャンプ"""
    if vm.tape[vm.ptr] == 0:
        # 対応する ] を探す（ネスト対応）
        depth = 1
        pc = vm.pc
        while pc < len(vm.code) and depth > 0:
            if vm.code[pc] == "[":
                depth += 1
            elif vm.code[pc] == "]":
                depth -= 1
                if depth == 0:
                    vm.pc = pc + 1
                    return
            pc += 1
        raise VMError("lenin", "対応する ] がない [")

def op_func_start(vm, arg=None):
    """( : 関数定義開始（糖衣用・VMではNOP）"""
    pass

def op_loop_end(vm, arg=None):
    """] : テープ値が非0なら対応する [ へジャンプ"""
    if vm.tape[vm.ptr] != 0:
        depth = 1
        pc = vm.pc - 2  # 直前の命令から逆算
        while pc >= 0 and depth > 0:
            if vm.code[pc] == "]":
                depth += 1
            elif vm.code[pc] == "[":
                depth -= 1
                if depth == 0:
                    vm.pc = pc + 1
                    return
            pc -= 1
        raise VMError("lenin", "対応する [ がない ]")

# ---- スターリン系列 ----

def op_func_end(vm, arg=None):
    """) : 関数定義終了（糖衣用・VMではNOP）"""
    pass

def op_right(vm, arg=None):
    vm.ptr += 1
    if vm.ptr >= len(vm.tape):
        raise VMError("stalin", "テープ右端を越えた")

def op_left(vm, arg=None):
    vm.ptr -= 1
    if vm.ptr < 0:
        raise VMError("stalin", "テープ左端を越えた")

def op_inc(vm, arg=None):
    vm.tape[vm.ptr] = (vm.tape[vm.ptr] + 1) % 256

def op_dec(vm, arg=None):
    vm.tape[vm.ptr] = (vm.tape[vm.ptr] - 1) % 256

def op_putc(vm, arg=None):
    vm.output.append(chr(vm.tape[vm.ptr]))

def op_getc(vm, arg=None):
    if vm.input_pos < len(vm.input_buf):
        vm.tape[vm.ptr] = ord(vm.input_buf[vm.input_pos])
        vm.input_pos += 1
    else:
        vm.tape[vm.ptr] = 0

def op_dup(vm, arg=None):
    v = vm.pop("stalin", "dup")
    vm.push(v); vm.push(v)

def op_drop(vm, arg=None):
    vm.pop("stalin", "drop")

def op_swap(vm, arg=None):
    b = vm.pop("stalin", "swap"); a = vm.pop("stalin", "swap")
    vm.push(b); vm.push(a)

def op_over(vm, arg=None):
    a = vm.peek(1)
    vm.push(a)

def op_rot(vm, arg=None):
    c = vm.pop("stalin", "rot"); b = vm.pop("stalin", "rot"); a = vm.pop("stalin", "rot")
    vm.push(b); vm.push(c); vm.push(a)

def op_add(vm, arg=None):
    b = vm.pop("stalin", "add"); a = vm.pop("stalin", "add")
    vm.push(a + b)

def op_sub(vm, arg=None):
    b = vm.pop("stalin", "sub"); a = vm.pop("stalin", "sub")
    vm.push(a - b)

def op_mul(vm, arg=None):
    b = vm.pop("stalin", "mul"); a = vm.pop("stalin", "mul")
    vm.push(a * b)

def op_div(vm, arg=None):
    b = vm.pop("stalin", "div"); a = vm.pop("stalin", "div")
    if b == 0:
        raise VMError("stalin", "0除算")
    if isinstance(a, int) and isinstance(b, int):
        # 整数除算は切り捨て（Pythonの // は負数で挙動が違うので int(a/b) を使う）
        vm.push(int(a / b))
    else:
        vm.push(a / b)

def op_mod(vm, arg=None):
    b = vm.pop("stalin", "mod"); a = vm.pop("stalin", "mod")
    if b == 0:
        raise VMError("stalin", "0除算")
    vm.push(a % b)

def op_eq(vm, arg=None):
    b = vm.pop("stalin", "eq"); a = vm.pop("stalin", "eq")
    vm.push(1 if a == b else 0)

def op_ne(vm, arg=None):
    b = vm.pop("stalin", "ne"); a = vm.pop("stalin", "ne")
    vm.push(1 if a != b else 0)

def op_lt(vm, arg=None):
    b = vm.pop("stalin", "lt"); a = vm.pop("stalin", "lt")
    vm.push(1 if a < b else 0)

def op_gt(vm, arg=None):
    b = vm.pop("stalin", "gt"); a = vm.pop("stalin", "gt")
    vm.push(1 if a > b else 0)

def op_and(vm, arg=None):
    b = vm.pop("stalin", "and"); a = vm.pop("stalin", "and")
    vm.push(1 if (a and b) else 0)

def op_or(vm, arg=None):
    b = vm.pop("stalin", "or"); a = vm.pop("stalin", "or")
    vm.push(1 if (a or b) else 0)

def op_not(vm, arg=None):
    a = vm.pop("stalin", "not")
    vm.push(1 if not a else 0)
'''
def op_jmp(vm, arg=None):
    addr = vm.pop("stalin", "jmp")
    if not isinstance(addr, int) or addr < 0 or addr >= len(vm.code):
        raise VMError("stalin", f"jmp先が範囲外: {addr}")
    vm.pc = addr

def op_jz(vm, arg=None):
    cond = vm.pop("stalin", "jz")
    addr = vm.pop("stalin", "jz")
    if not isinstance(addr, int) or addr < 0 or addr >= len(vm.code):
        raise VMError("stalin", f"jz先が範囲外: {addr}")
    if cond == 0:
        vm.pc = addr

def op_jnz(vm, arg=None):
    cond = vm.pop("stalin", "jnz")
    addr = vm.pop("stalin", "jnz")
    if not isinstance(addr, int) or addr < 0 or addr >= len(vm.code):
        raise VMError("stalin", f"jnz先が範囲外: {addr}")
    if cond != 0:
        vm.pc = addr
'''
def op_jmp(vm, arg=None):
    addr = vm.pop("stalin", "jmp")
    if not isinstance(addr, int) or addr < 0 or addr > len(vm.code):
        raise VMError("stalin", f"jmp先が範囲外: {addr}")
    vm.pc = addr

def op_jz(vm, arg=None):
    cond = vm.pop("stalin", "jz")
    addr = vm.pop("stalin", "jz")
    if not isinstance(addr, int) or addr < 0 or addr > len(vm.code):
        raise VMError("stalin", f"jz先が範囲外: {addr}")
    if cond == 0:
        vm.pc = addr

def op_jnz(vm, arg=None):
    cond = vm.pop("stalin", "jnz")
    addr = vm.pop("stalin", "jnz")
    if not isinstance(addr, int) or addr < 0 or addr > len(vm.code):
        raise VMError("stalin", f"jnz先が範囲外: {addr}")
    if cond != 0:
        vm.pc = addr

def op_call(vm, arg=None):
    print(f"[DEBUG] call: stack={vm.stack}", file=sys.stderr)
    addr = vm.pop("stalin", "call")
    print(f"[DEBUG] call after pop: stack={vm.stack}, addr={addr}", file=sys.stderr)
    if not isinstance(addr, int) or addr < 0 or addr >= len(vm.code):
        raise VMError("stalin", f"call先が範囲外: {addr}")
    frame = Frame(return_pc=vm.pc)
    vm.frames.append(frame)
    vm.pc = addr

def op_ret(vm, arg=None):
    if not vm.frames:
        raise VMError("stalin", "対応する call がない ret")
    frame = vm.frames.pop()
    vm.pc = frame.return_pc

def op_nop(vm, arg=None):
    pass

# ---- フルシチョフ系列 ----

def op_push(vm, arg=None):
    """push : スタックトップの値をそのまま積む（リテラル用）
    実はリテラルはパーサが直接スタックに積む想定。
    ここでは「即値リテラルが命令列に埋め込まれている」ケースを想定し、
    vm.pc の次の要素を即値として読む方式も考えられるが、
    Phase 2 では「リテラルはパーサが push 命令に変換し、
    push の引数として値を渡す」形にする。
    簡易実装として、push は「スタックトップを複製」ではなく
    「次に積まれる値」を待つ。実際にはパーサが push_int/push_str を
    直接使うので、この命令は NOP に近い。
    """
    # リテラルはパーサが直接スタックに積むため、ここでは何もしない
    pass

def op_pop(vm, arg=None):
    """pop : スタックトップを変数へ代入（変数名はスタックに積まれている想定）"""
    name = vm.pop("khrushchev", "pop")
    if not isinstance(name, str):
        raise VMError("khrushchev", f"変数名が文字列でない: {name!r}")
    val = vm.pop("khrushchev", "pop")
    vm.set_var(name, val)
'''
def op_load(vm, arg=None):
    """load : 変数読み込み（変数名はスタックに積まれている想定）"""
    name = vm.pop("khrushchev", "load")
    if not isinstance(name, str):
        raise VMError("khrushchev", f"変数名が文字列でない: {name!r}")
    vm.push(vm.get_var(name))
'''
def op_load(vm, arg=None):
    """load : 即値引数で変数名を受け取る（("load", "x") の形）。
    arg が None ならスタックから変数名を pop する方式も許容。"""
    if arg is None:
        name = vm.pop("khrushchev", "load")
    else:
        name = arg
    if not isinstance(name, str):
        raise VMError("khrushchev", f"変数名が文字列でない: {name!r}")
    vm.push(vm.get_var(name))
'''
def op_store(vm, arg=None):
    """store : 変数書き込み（値、変数名の順でスタックに積まれている想定）"""
    name = vm.pop("khrushchev", "store")
    if not isinstance(name, str):
        raise VMError("khrushchev", f"変数名が文字列でない: {name!r}")
    val = vm.pop("khrushchev", "store")
    vm.set_var(name, val)
'''
'''
def op_store(vm, arg=None):
    name = vm.pop("khrushchev", "store")
    if not isinstance(name, str):
        raise VMError("khrushchev", f"変数名が文字列でない: {name!r}")
    val = vm.pop("khrushchev", "store")
    vm.set_var(name, val)
'''
def op_store(vm, arg=None):
    print(f"[DEBUG] store before: stack={vm.stack}, arg={arg!r}", file=sys.stderr)
    """store : スタックから変数名と値を pop して代入。
    arg があれば変数名として使う（("store", "x") の形）。"""
    if arg is None:
        name = vm.pop("khrushchev", "store")
    else:
        name = arg
    if not isinstance(name, str):
        raise VMError("khrushchev", f"変数名が文字列でない: {name!r}")
    val = vm.pop("khrushchev", "store")
    print(f"[DEBUG] store after: name={name!r}, val={val!r}, stack={vm.stack}", file=sys.stderr)
    vm.set_var(name, val)

def op_alloc(vm, arg=None):
    size = vm.pop("khrushchev", "alloc")
    if not isinstance(size, int) or size < 0:
        raise VMError("khrushchev", f"allocサイズが不正: {size!r}")
    vm.push([0] * size)

def op_free(vm, arg=None):
    vm.pop("khrushchev", "free")  # Python GCに任せる

def op_puts(vm, arg=None):
    v = vm.pop("khrushchev", "puts")
    vm.output.append(str(v))

def op_gets(vm, arg=None):
    """gets : 標準入力から1行読む"""
    if vm.input_pos >= len(vm.input_buf):
        vm.push("")
        return
    nl = vm.input_buf.find("\n", vm.input_pos)
    if nl == -1:
        s = vm.input_buf[vm.input_pos:]
        vm.input_pos = len(vm.input_buf)
    else:
        s = vm.input_buf[vm.input_pos:nl]
        vm.input_pos = nl + 1
    vm.push(s)

def op_putc_str(vm, arg=None):
    """putc : スタックトップの値を1バイト出力（文字列/整数両対応）"""
    v = vm.pop("khrushchev", "putc")
    if isinstance(v, int):
        vm.output.append(chr(v & 0xFF))
    else:
        vm.output.append(str(v)[:1] if str(v) else "")

def op_getc_str(vm, arg=None):
    """getc : 標準入力から1バイト読む"""
    if vm.input_pos < len(vm.input_buf):
        ch = vm.input_buf[vm.input_pos]
        vm.input_pos += 1
        vm.push(ord(ch))
    else:
        vm.push(0)

def op_len(vm, arg=None):
    v = vm.pop("khrushchev", "len")
    try:
        vm.push(len(v))
    except TypeError:
        raise VMError("khrushchev", f"lenできない値: {v!r}")

def op_concat(vm, arg=None):
    b = vm.pop("khrushchev", "concat"); a = vm.pop("khrushchev", "concat")
    vm.push(str(a) + str(b))

# ---- ブレジネフ系列 ----

def op_slice(vm, arg=None):
    end = vm.pop("brezhnev", "slice")
    start = vm.pop("brezhnev", "slice")
    s = vm.pop("brezhnev", "slice")
    vm.push(s[start:end])

def op_index(vm, arg=None):
    needle = vm.pop("brezhnev", "index")
    hay = vm.pop("brezhnev", "index")
    try:
        vm.push(hay.index(needle))
    except ValueError:
        vm.push(-1)

def op_open(vm, arg=None):
    mode = vm.pop("brezhnev", "open")
    path = vm.pop("brezhnev", "open")
    try:
        f = open(path, mode, encoding="utf-8")
    except OSError as e:
        raise VMError("brezhnev", f"ファイルが開けない: {e}")
    fd = vm.next_fd
    vm.next_fd += 1
    vm.files[fd] = f
    vm.push(fd)

def op_read(vm, arg=None):
    fd = vm.pop("brezhnev", "read")
    if fd not in vm.files:
        raise VMError("brezhnev", f"無効なfd: {fd}")
    vm.push(vm.files[fd].read())

def op_write(vm, arg=None):
    data = vm.pop("brezhnev", "write")
    fd = vm.pop("brezhnev", "write")
    if fd not in vm.files:
        raise VMError("brezhnev", f"無効なfd: {fd}")
    vm.files[fd].write(str(data))

def op_close(vm, arg=None):
    fd = vm.pop("brezhnev", "close")
    if fd not in vm.files:
        raise VMError("brezhnev", f"無効なfd: {fd}")
    vm.files[fd].close()
    del vm.files[fd]

def op_seek(vm, arg=None):
    pos = vm.pop("brezhnev", "seek")
    fd = vm.pop("brezhnev", "seek")
    if fd not in vm.files:
        raise VMError("brezhnev", f"無効なfd: {fd}")
    vm.files[fd].seek(pos)

def op_time(vm, arg=None):
    import time
    vm.push(time.time())

def op_rand(vm, arg=None):
    import random
    vm.push(random.random())

def op_exit(vm, arg=None):
    vm.halted = True

def op_debug(vm, arg=None):
    v = vm.pop("brezhnev", "debug")
    vm.output.append(f"[DEBUG] {v!r}\n")

def op_assert(vm, arg=None):
    cond = vm.pop("brezhnev", "assert")
    if not cond:
        raise VMError("brezhnev", "assert失敗")

def op_int(vm, arg=None):
    v = vm.pop("brezhnev", "int")
    try:
        vm.push(int(v))
    except (ValueError, TypeError):
        raise VMError("brezhnev", f"intできない値: {v!r}")

def op_float(vm, arg=None):
    v = vm.pop("brezhnev", "float")
    try:
        vm.push(float(v))
    except (ValueError, TypeError):
        raise VMError("brezhnev", f"floatできない値: {v!r}")

def op_str(vm, arg=None):
    v = vm.pop("brezhnev", "str")
    vm.push(str(v))

def op_array(vm, arg=None):
    n = vm.pop("brezhnev", "array")
    if not isinstance(n, int) or n < 0:
        raise VMError("brezhnev", f"arrayサイズが不正: {n!r}")
    vm.push([0] * n)

def op_aget(vm, arg=None):
    idx = vm.pop("brezhnev", "aget")
    arr = vm.pop("brezhnev", "aget")
    try:
        vm.push(arr[idx])
    except (IndexError, TypeError):
        raise VMError("brezhnev", f"配列範囲外: {idx}")

def op_aset(vm, arg=None):
    val = vm.pop("brezhnev", "aset")
    idx = vm.pop("brezhnev", "aset")
    arr = vm.pop("brezhnev", "aset")
    try:
        arr[idx] = val
    except (IndexError, TypeError):
        raise VMError("brezhnev", f"配列範囲外: {idx}")

def op_alen(vm, arg=None):
    arr = vm.pop("brezhnev", "alen")
    try:
        vm.push(len(arr))
    except TypeError:
        raise VMError("brezhnev", f"alenできない値: {arr!r}")

# ---- アンドロポフ系列 ----

def op_env(vm, arg=None):
    import os
    name = vm.pop("andropov", "env")
    vm.push(os.environ.get(name, ""))

def op_args(vm, arg=None):
    import sys
    vm.push(list(sys.argv[2:]))  # argv[0]=script, argv[1]=ussr file

def op_stdin(vm, arg=None):
    vm.push("<stdin>")

# ---- チェルネンコ系列 ----

def op_stdout(vm, arg=None):
    vm.push("<stdout>")

def op_stderr(vm, arg=None):
    vm.push("<stderr>")

# ---- ゴルバチョフ系列 ----

def op_catch(vm, arg=None):
    """catch : 例外捕捉（Phase 2 では簡易実装・未使用）"""
    pass

def op_throw(vm, arg=None):
    msg = vm.pop("gorbachev", "throw")
    raise VMError("gorbachev", f"例外送出: {msg}")

def op_try(vm, arg=None):
    pass

def op_finally(vm, arg=None):
    pass

def op_import(vm, arg=None):
    raise VMError("gorbachev", "import は Phase 4 以降で実装")

def op_export(vm, arg=None):
    pass

def op_halt(vm, arg=None):
    vm.halted = True

def op_push_imm(vm, arg=None):
    vm.push(arg)

def op_push_str(vm, arg=None):
    print(f"[DEBUG] push_str before: stack={vm.stack}, arg={arg!r}", file=sys.stderr)
    vm.push(arg)
    print(f"[DEBUG] push_str after: stack={vm.stack}", file=sys.stderr)

'''
def op_load_imm(vm, arg=None):
    """変数名を即値で受け取る load"""
    vm.push(vm.get_var(arg))
def op_load(vm, arg=None):
    name = vm.pop("khrushchev", "load")
    if not isinstance(name, str):
        raise VMError("khrushchev", f"変数名が文字列でない: {name!r}")
    vm.push(vm.get_var(name))
'''
'''
def op_store_imm(vm, arg=None):
    """変数名を即値で受け取る store（値はスタックトップ）"""
    val = vm.pop("khrushchev", "store")
    vm.set_var(arg, val)
'''
# ===== 命令ディスパッチ表 =====

OPS = {
    # レーニン
    "[": op_loop_start,
    "(": op_func_start,
    "]": op_loop_end,
    # スターリン
    ")": op_func_end,
    ">": op_right,
    "<": op_left,
    "+": op_inc,
    "-": op_dec,
    ".": op_putc,
    ",": op_getc,
    "dup": op_dup,
    "drop": op_drop,
    "swap": op_swap,
    "over": op_over,
    "rot": op_rot,
    "add": op_add,
    "sub": op_sub,
    "mul": op_mul,
    "div": op_div,
    "mod": op_mod,
    "eq": op_eq,
    "ne": op_ne,
    "lt": op_lt,
    "gt": op_gt,
    "and": op_and,
    "or": op_or,
    "not": op_not,
    "jmp": op_jmp,
    "jz": op_jz,
    "jnz": op_jnz,
    "call": op_call,
    "ret": op_ret,
    "nop": op_nop,
    # フルシチョフ
    "push": op_push,
    "pop": op_pop,
    "load": op_load,
    "store": op_store,
    "alloc": op_alloc,
    "free": op_free,
    "puts": op_puts,
    "gets": op_gets,
    "putc": op_putc_str,
    "getc": op_getc_str,
    "len": op_len,
    "concat": op_concat,
    # ブレジネフ
    "slice": op_slice,
    "index": op_index,
    "open": op_open,
    "read": op_read,
    "write": op_write,
    "close": op_close,
    "seek": op_seek,
    "time": op_time,
    "rand": op_rand,
    "exit": op_exit,
    "debug": op_debug,
    "assert": op_assert,
    "int": op_int,
    "float": op_float,
    "str": op_str,
    "array": op_array,
    "aget": op_aget,
    "aset": op_aset,
    "alen": op_alen,
    # アンドロポフ
    "env": op_env,
    "args": op_args,
    "stdin": op_stdin,
    # チェルネンコ
    "stdout": op_stdout,
    "stderr": op_stderr,
    # ゴルバチョフ
    "catch": op_catch,
    "throw": op_throw,
    "try": op_try,
    "finally": op_finally,
    "import": op_import,
    "export": op_export,
    "halt": op_halt,
    #
    "push": op_push_imm,
    "push_str": op_push_str,
    #"load": op_load_imm,
    #"store": op_store_imm,
}


# ===== 動作確認用 =====

if __name__ == "__main__":
    # 簡単なテスト: テープに1を入れて出力（'A' = 65）
    # 命令列を直接書いて実行
    code = [
        # テープ[0] = 65
        # '+' を65回（ここでは add で代用）
    ]
    # テスト1: テープ[0] = 65 → 出力
    code = ["+"] * 65 + ["."]
    vm = VM(code, {})
    vm.run()
    print(repr(vm.get_output()))  # 'A'

    # テスト2: スタックで 1+2=3 → 出力
    code2 = []  # リテラルはパーサが積むので、ここでは直接スタックに積む
    vm2 = VM(code2, {})
    vm2.push(1); vm2.push(2); vm2.push(3)
    # 直接OPSを呼ぶ
    OPS["add"](vm2)
    print("1+2 =", vm2.stack)  # [1, 2, 3] ではなく... あ、push順の問題
    # 正しくは 1,2 を積んで add
    vm3 = VM([], {})
    vm3.push(1); vm3.push(2)
    OPS["add"](vm3)
    print("1+2 =", vm3.stack)  # [3]

    # テスト3: 0除算エラー
    vm4 = VM([], {})
    vm4.push(1); vm4.push(0)
    try:
        OPS["div"](vm4)
    except VMError as e:
        print("エラー:", e.format())  # スターリンエラー: 0除算, 粛清