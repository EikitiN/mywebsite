#!/usr/bin/env python3
# sugar_lexer.py - 中置糖衣用トークナイザ
# Phase 1 のトークナイザを拡張し、キーワード・演算子・区切りを認識

import unicodedata
from dataclasses import dataclass

from lexer import Token as LeaderToken, _match_leader_at, LEADERS, normalize
import sugar_config as C


@dataclass
class Token:
    kind: str      # 'KW' | 'OP' | 'PUNCT' | 'INT' | 'STR' | 'IDENT' | 'LEADER' | 'EOF'
    value: object
    line: int
    col: int
    raw: str

    def __repr__(self):
        return f"Token({self.kind}, {self.value!r}, {self.line}:{self.col})"


class SugarLexError(Exception):
    def __init__(self, msg, line, col, raw=""):
        super().__init__(msg)
        self.msg = msg
        self.line = line
        self.col = col
        self.raw = raw

    def format(self):
        s = f"構文エラー: {self.msg} (行{self.line}, 列{self.col})"
        if self.raw:
            s += f" near {self.raw!r}"
        return s


# 演算子を長い順に（<= を < より先にマッチさせる）
_OPS_SORTED = sorted(
    list(C.BINARY_OPS.keys()) + list(C.UNARY_OPS) + [C.OP_ASSIGN, C.OP_INC, C.OP_DEC],
    key=len, reverse=True
)
# 重複除去
_OPS_SORTED = list(dict.fromkeys(_OPS_SORTED))

_PUNCTS = set("(){}[];,")


def tokenize(src: str) -> list[Token]:
    tokens = []
    n = len(src)
    i = 0
    line = 1
    col = 1

    def advance(k=1):
        nonlocal i, line, col
        for _ in range(k):
            if i < n and src[i] == "\n":
                line += 1
                col = 1
            else:
                col += 1
            i += 1

    def peek(k=0):
        return src[i + k] if i + k < n else ""

    while i < n:
        ch = src[i]

        # 空白
        if ch.isspace():
            advance()
            continue

        # コメント
        if ch == "#":
            while i < n and src[i] != "\n":
                advance()
            continue

        start_line, start_col = line, col
        start_i = i

        # 文字列リテラル
        if ch == '"':
            advance()
            buf = []
            while i < n and src[i] != '"':
                if src[i] == "\\":
                    advance()
                    if i >= n:
                        raise SugarLexError("文字列が閉じられていない", start_line, start_col, '"')
                    esc = src[i]
                    if esc == "n": buf.append("\n")
                    elif esc == "t": buf.append("\t")
                    elif esc == "r": buf.append("\r")
                    elif esc == '"': buf.append('"')
                    elif esc == "\\": buf.append("\\")
                    elif esc == "0": buf.append("\0")
                    else: buf.append(esc)
                    advance()
                else:
                    buf.append(src[i])
                    advance()
            if i >= n:
                raise SugarLexError("文字列が閉じられていない", start_line, start_col, '"')
            advance()
            raw = src[start_i:i]
            tokens.append(Token("STR", "".join(buf), start_line, start_col, raw))
            continue

        # 整数リテラル
        if ch.isdigit() or (ch == "-" and peek(1).isdigit()):
            # ただし "-" の後に数字が続く場合のみ負数とみなす
            # （"a - 1" の "-" は演算子）
            # ここでは「直前が値でない」場合のみ負数とする簡易判定
            prev_is_value = bool(tokens) and tokens[-1].kind in ("INT", "STR", "IDENT", "LEADER") or (
                bool(tokens) and tokens[-1].kind == "PUNCT" and tokens[-1].value in (")", "]", "}")
            )
            if ch == "-" and prev_is_value:
                # 演算子として処理
                pass
            else:
                raw_start = i
                if ch == "-":
                    advance()
                if src[i:i+2].lower() == "0x":
                    advance(2)
                    hex_start = i
                    while i < n and src[i] in "0123456789abcdefABCDEF":
                        advance()
                    if i == hex_start:
                        raise SugarLexError("16進数リテラルが不正", start_line, start_col, src[raw_start:i])
                    val = int(src[hex_start:i], 16)
                    if src[raw_start] == "-":
                        val = -val
                else:
                    while i < n and src[i].isdigit():
                        advance()
                    val = int(src[raw_start:i])
                raw = src[raw_start:i]
                tokens.append(Token("INT", val, start_line, start_col, raw))
                continue

        # 演算子（長い順）
        matched_op = None
        for op in _OPS_SORTED:
            if src.startswith(op, i):
                matched_op = op
                break
        if matched_op is not None:
            advance(len(matched_op))
            tokens.append(Token("OP", matched_op, start_line, start_col, matched_op))
            continue

        # 区切り
        if ch in _PUNCTS:
            advance()
            tokens.append(Token("PUNCT", ch, start_line, start_col, ch))
            continue

        # 指導者名（最長一致）
        matched = _match_leader_at(src, i)
        if matched is not None:
            alias_norm, L, consumed = matched
            count = 1
            pos = i + consumed
            while True:
                m2 = _match_leader_at(src, pos)
                if m2 is None:
                    break
                _, L2, consumed2 = m2
                if L2 is not L:
                    break
                count += 1
                pos += consumed2
            raw = src[i:pos]
            tokens.append(Token("LEADER", (L, count), start_line, start_col, raw))
            advance(pos - i)
            continue

        # 識別子（キーワード or 変数名）
        if ch.isascii() and (ch.isalpha() or ch == "_"):
            raw_start = i
            while i < n and src[i].isascii() and (src[i].isalnum() or src[i] == "_"):
                advance()
            raw = src[raw_start:i]
            if raw in C.KEYWORDS:
                tokens.append(Token("KW", raw, start_line, start_col, raw))
            else:
                tokens.append(Token("IDENT", raw, start_line, start_col, raw))
            continue

        # 日本語キーワード（将来の名前変更用）
        # 識別子がASCIIでない場合、キーワード辞書と照合
        # （例: "もし" を KW として認識）
        kw_match = None
        for kw in C.KEYWORDS:
            if src.startswith(kw, i):
                # 後ろが識別子文字でないことを確認
                end = i + len(kw)
                if end >= n or not (src[end].isalnum() or src[end] == "_"):
                    kw_match = kw
                    break
        if kw_match is not None:
            advance(len(kw_match))
            tokens.append(Token("KW", kw_match, start_line, start_col, kw_match))
            continue

        raise SugarLexError(f"未知のトークン {ch!r}", start_line, start_col, ch)

    tokens.append(Token("EOF", None, line, col, ""))
    return tokens