#!/usr/bin/env python3
# parser_postfix.py - USSR年号言語 後置記法パーサ（Phase 3）
# トークン列 → 命令列（リテラル埋め込み・ラベル解決）

from lexer import Token, tokenize, LexError


# ===== 年号テーブル（SPEC.md 3章準拠） =====

YEAR_TABLE = {
    # レーニン（1922-1924, 3年）
    #基礎
    ("lenin", 1): "[",
    ("lenin", 2): "(",   # NOP的
    ("lenin", 3): "]",
    # スターリン（1924-1953, 30年）
    #基礎、基本演算独裁
    ("stalin", 1): ")",  # NOP的
    ("stalin", 2): ">",
    ("stalin", 3): "<",
    ("stalin", 4): "+",
    ("stalin", 5): "-",
    ("stalin", 6): ".",
    ("stalin", 7): ",",
    ("stalin", 8): "dup",
    ("stalin", 9): "drop",
    ("stalin", 10): "swap",
    ("stalin", 11): "over",
    ("stalin", 12): "rot",
    ("stalin", 13): "add",
    ("stalin", 14): "sub",
    ("stalin", 15): "mul",
    ("stalin", 16): "div",
    ("stalin", 17): "mod",
    ("stalin", 18): "eq",
    ("stalin", 19): "ne",
    ("stalin", 20): "lt",
    ("stalin", 21): "gt",
    ("stalin", 22): "and",
    ("stalin", 23): "or",
    ("stalin", 24): "not",
    ("stalin", 25): "jmp",
    ("stalin", 26): "jz",
    ("stalin", 27): "jnz",
    ("stalin", 28): "call",
    ("stalin", 29): "ret",
    ("stalin", 30): "nop",
    # マレンコフ（1953, 1年）
    #スターリン時代の終わり→区切り→nop
    ("malenkov", 1): "nop",
    # フルシチョフ（1953-1964, 12年）
    #メモリ管理や会報など、雪どけ
    ("khrushchev", 1): "push",   # NOP的（リテラルはパーサが直接埋める）
    ("khrushchev", 2): "pop",
    ("khrushchev", 3): "load",
    ("khrushchev", 4): "store",
    ("khrushchev", 5): "alloc",
    ("khrushchev", 6): "free",
    ("khrushchev", 7): "puts",
    ("khrushchev", 8): "gets",
    ("khrushchev", 9): "putc",
    ("khrushchev", 10): "getc",
    ("khrushchev", 11): "len",
    ("khrushchev", 12): "concat",
    # ブレジネフ（1964-1982, 19年）
    #I/O, 配列, 型, 官僚の地位固定化
    ("brezhnev", 1): "slice",
    ("brezhnev", 2): "index",
    ("brezhnev", 3): "open",
    ("brezhnev", 4): "read",
    ("brezhnev", 5): "write",
    ("brezhnev", 6): "close",
    ("brezhnev", 7): "seek",
    ("brezhnev", 8): "time",
    ("brezhnev", 9): "rand",
    ("brezhnev", 10): "exit",
    ("brezhnev", 11): "debug",
    ("brezhnev", 12): "assert",
    ("brezhnev", 13): "int",
    ("brezhnev", 14): "float",
    ("brezhnev", 15): "str",
    ("brezhnev", 16): "array",
    ("brezhnev", 17): "aget",
    ("brezhnev", 18): "aset",
    ("brezhnev", 19): "alen",
    # アンドロポフ（1982-1984, 3年）
    #元KBG議員→情報入力(収集)
    ("andropov", 1): "env",
    ("andropov", 2): "args",
    ("andropov", 3): "stdin",
    # チェルネンコ（1984-1985, 2年）
    #葬儀外交(出力)と崩壊に進む(エラー)
    ("chernenko", 1): "stdout",
    ("chernenko", 2): "stderr",
    # ゴルバチョフ（1985-1991, 7年）
    #崩壊→エラー処理、新思考外交、崩壊それ自体
    ("gorbachev", 1): "catch",
    ("gorbachev", 2): "throw",
    ("gorbachev", 3): "try",
    ("gorbachev", 4): "finally",
    ("gorbachev", 5): "import",
    ("gorbachev", 6): "export",
    ("gorbachev", 7): "halt",
}


class ParseError(Exception):
    """構文エラー（系列が特定できないもの）"""
    def __init__(self, msg, line=0, col=0):
        super().__init__(msg)
        self.msg = msg
        self.line = line
        self.col = col

    def format(self):
        return f"構文エラー: {self.msg} (行{self.line}, 列{self.col})"

'''
def parse_postfix(tokens: list[Token]) -> tuple[list, dict[str, int]]:
    """
    トークン列を命令列に変換する。
    戻り値: (code, labels)
      code: list[str | tuple]  -- 命令名 or ("push", 値) など
      labels: dict[str, int]   -- ラベル名 → 命令列インデックス
    """
    code = []
    labels = {}
    # ラベルは Phase 3 では使わない（後置記法では jmp 先は数値で直接指定）
    # ただし将来の糖衣用に空の dict を返す

    for t in tokens:
        if t.kind == "EOF":
            break

        if t.kind == "LEADER":
            L, count = t.value
            series = L["series"]
            key = (series, count)
            if key not in YEAR_TABLE:
                # 範囲外エラー（系列別）
                from vm import VMError
                raise VMError(series, f"連続回数{count}が範囲外(1..{L['years']})")
            op = YEAR_TABLE[key]
            # push は NOP 扱い（リテラルはパーサが直接埋める）
            if op == "push":
                # 次に来るリテラルを待つ…が、後置記法では
                # リテラルが直接命令列に埋め込まれるので、push 自体は不要
                continue
            code.append(op)

        elif t.kind == "INT":
            # 即値プッシュ
            code.append(("push", t.value))

        elif t.kind == "STR":
            # 文字列プッシュ
            code.append(("push_str", t.value))

        elif t.kind == "IDENT":
            # 変数名 → load（後置記法では変数名は「読み込み」を意味する）
            code.append(("load", t.value))

        else:
            raise ParseError(f"未知のトークン種別 {t.kind}", t.line, t.col)

    return code, labels
'''
def parse_postfix(tokens):
    code = []
    positions = []  # code[i] に対応する (line, col, raw)
    for t in tokens:
        if t.kind == "EOF":
            break
        if t.kind == "LEADER":
            L, count = t.value
            series = L["series"]
            key = (series, count)
            if key not in YEAR_TABLE:
                # 範囲外エラー（系列別）
                from vm import VMError
                raise VMError(series, f"連続回数{count}が範囲外(1..{L['years']})")
            op = YEAR_TABLE[key]
            # push は NOP 扱い（リテラルはパーサが直接埋める）
            if op == "push":
                # 次に来るリテラルを待つ…が、後置記法では
                # リテラルが直接命令列に埋め込まれるので、push 自体は不要
                continue
            code.append(op)
            positions.append((t.line, t.col, t.raw))
        elif t.kind == "INT":
            code.append(("push", t.value))
            positions.append((t.line, t.col, t.raw))
        elif t.kind == "STR":
            code.append(("push_str", t.value))
            positions.append((t.line, t.col, t.raw))
        elif t.kind == "IDENT":
            code.append(("load", t.value))
            positions.append((t.line, t.col, t.raw))
    return code, {}, positions


def parse_file(path: str) -> tuple[list, dict[str, int]]:
    src = open(path, encoding="utf-8").read()
    try:
        tokens = tokenize(src)
    except LexError as e:
        raise ParseError(e.msg, e.line, e.col)
    return parse_postfix(tokens)