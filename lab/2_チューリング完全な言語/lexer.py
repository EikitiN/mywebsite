#!/usr/bin/env python3
# lexer.py - USSR年号言語 トークナイザ（Phase 1）
# 指導者名の最長一致パース + 連続回数カウント + リテラルパース

import unicodedata
from dataclasses import dataclass
from typing import Optional

# ===== トークン定義 =====

@dataclass
class Token:
    kind: str          # 'LEADER' | 'INT' | 'STR' | 'IDENT' | 'EOF'
    value: object      # LEADER: (指導者dict, 連続回数), INT: int, STR: str, IDENT: str
    line: int
    col: int
    raw: str           # 元の文字列（エラー表示用）

    def __repr__(self):
        return f"Token({self.kind}, {self.value!r}, {self.line}:{self.col})"


class LexError(Exception):
    """字句解析エラー（構文エラー扱い）"""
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


# ===== 指導者定義（SPEC.md 3章準拠） =====

LEADERS = [
    {
        "name": "レーニン",
        "years": 3, "start": 1922,
        "aliases": [
            "レーニン", "ウラジーミル・レーニン", "ウラジーミルレーニン",
            "ウラジーミル", "イリイチ", "ウリヤノフ",
            "Ленин", "Владимир Ленин", "ВладимирЛенин",
        ],
        "series": "lenin",
    },
    {
        "name": "スターリン",
        "years": 30, "start": 1924,
        "aliases": [
            "スターリン", "ヨシフ・スターリン", "ヨシフスターリン",
            "ヨシフ", "ソセロ",
            "Сталин", "Иосиф Сталин", "ИосифСталин",
        ],
        "series": "stalin",
    },
    {
        "name": "マレンコフ",
        "years": 1, "start": 1953,
        "aliases": [
            "マレンコフ", "ゲオルギー・マレンコフ", "ゲオルギーマレンコフ",
            "Маленков", "Георгий Маленков",
        ],
        "series": "malenkov",
    },
    {
        "name": "フルシチョフ",
        "years": 12, "start": 1953,
        "aliases": [
            "フルシチョフ", "ニキータ・フルシチョフ", "ニキータフルシチョフ",
            "ニキータ",
            "Хрущёв", "Хрущев", "Никита Хрущёв", "НикитаХрущёв",
        ],
        "series": "khrushchev",
    },
    {
        "name": "ブレジネフ",
        "years": 19, "start": 1964,
        "aliases": [
            "ブレジネフ", "レオニード・ブレジネフ", "レオニードブレジネフ",
            "Брежнев", "Леонид Брежнев", "ЛеонидБрежнев",
        ],
        "series": "brezhnev",
    },
    {
        "name": "アンドロポフ",
        "years": 3, "start": 1982,
        "aliases": [
            "アンドロポフ", "ユーリ・アンドロポフ", "ユーリアンドロポフ",
            "Андропов", "Юрий Андропов", "ЮрийАндропов",
        ],
        "series": "andropov",
    },
    {
        "name": "チェルネンコ",
        "years": 2, "start": 1984,
        "aliases": [
            "チェルネンコ", "コンスタンチン・チェルネンコ",
            "コンスタンチンチェルネンコ",
            "Черненко", "Константин Черненко", "КонстантинЧерненко",
        ],
        "series": "chernenko",
    },
    {
        "name": "ゴルバチョフ",
        "years": 7, "start": 1985,
        "aliases": [
            "ゴルバチョフ", "ミハイル・ゴルバチョフ", "ミハイルゴルバチョフ",
            "Горбачёв", "Горбачев", "Михаил Горбачёв", "МихаилГорбачёв",
        ],
        "series": "gorbachev",
    },
]


def normalize(s: str) -> str:
    """NFKC正規化 + 小文字化 + 空白除去"""
    s = unicodedata.normalize("NFKC", s)
    s = s.lower()
    # 空白・全角空白・タブ・改行を除去
    s = "".join(ch for ch in s if not ch.isspace())
    return s


# 正規化済み別名 → 指導者dict
_NORM_ALIAS = {}
for _L in LEADERS:
    for _a in _L["aliases"]:
        _NORM_ALIAS[normalize(_a)] = _L

# 最長一致用に長い順でソート
_NORM_ALIAS_LIST = sorted(_NORM_ALIAS.items(), key=lambda x: len(x[0]), reverse=True)


def _match_leader(s: str, i: int):
    """位置 i から最長一致で指導者名を探す。見つからなければ None"""
    for alias, L in _NORM_ALIAS_LIST:
        if s.startswith(alias, i):
            return alias, L
    return None


# ===== 字句解析 =====

def tokenize(src: str) -> list[Token]:
    """
    ソース文字列をトークン列に変換する。
    指導者名の連続は1つの LEADER トークン（連続回数付き）にまとめる。
    """
    tokens: list[Token] = []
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

        # --- 空白・改行 ---
        if ch.isspace():
            advance()
            continue

        # --- コメント ---
        if ch == "#":
            while i < n and src[i] != "\n":
                advance()
            continue

        # --- 区切り文字（無視） ---
        if ch in ",;":
            advance()
            continue

        start_line, start_col = line, col
        start_i = i

        # --- 文字列リテラル ---
        if ch == '"':
            advance()  # opening quote
            buf = []
            while i < n and src[i] != '"':
                if src[i] == "\\":
                    advance()
                    if i >= n:
                        raise LexError("文字列が閉じられていない", start_line, start_col, '"')
                    esc = src[i]
                    if esc == "n": buf.append("\n")
                    elif esc == "t": buf.append("\t")
                    elif esc == "r": buf.append("\r")
                    elif esc == '"': buf.append('"')
                    elif esc == "\\": buf.append("\\")
                    elif esc == "0": buf.append("\0")
                    else: buf.append(esc)  # 未知エスケープはそのまま
                    advance()
                else:
                    buf.append(src[i])
                    advance()
            if i >= n:
                raise LexError("文字列が閉じられていない", start_line, start_col, '"')
            advance()  # closing quote
            raw = src[start_i:i]
            tokens.append(Token("STR", "".join(buf), start_line, start_col, raw))
            continue

        # --- 整数リテラル ---
        if ch.isdigit() or (ch == "-" and peek(1).isdigit()):
            raw_start = i
            if ch == "-":
                advance()
            if src[i:i+2].lower() == "0x":
                advance(2)
                hex_start = i
                while i < n and src[i] in "0123456789abcdefABCDEF":
                    advance()
                if i == hex_start:
                    raise LexError("16進数リテラルが不正", start_line, start_col, src[raw_start:i])
                val = int(src[hex_start:i], 16)
                if raw_start < i and src[raw_start] == "-":
                    val = -val
            else:
                while i < n and src[i].isdigit():
                    advance()
                val = int(src[raw_start:i])
            raw = src[raw_start:i]
            tokens.append(Token("INT", val, start_line, start_col, raw))
            continue

        # --- 変数名（ASCII識別子） ---
        if ch.isascii() and (ch.isalpha() or ch == "_"):
            raw_start = i
            while i < n and src[i].isascii() and (src[i].isalnum() or src[i] == "_"):
                advance()
            raw = src[raw_start:i]
            tokens.append(Token("IDENT", raw, start_line, start_col, raw))
            continue

        # --- 指導者名（最長一致 + 連続回数カウント） ---
        # まず正規化してからマッチさせる必要があるが、位置情報を保つため
        # 「正規化済み文字列」と「元の位置」の対応を取る。
        # ここでは簡易的に、現在位置から指導者名の生の別名を探す。
        # 別名は正規化済みなので、生の文字列でも一致するよう正規化して比較する。
        #
        # 実装: 現在位置から、各別名の生表記（正規化前）も含めて探す。
        # ただし SPEC では「NFKC正規化 + 小文字化 + 空白除去」で同値なので、
        # 生の表記ゆれ（全角/半角、大文字/小文字、空白有無）を吸収する必要がある。
        #
        # 簡易実装: 現在位置から「空白を飛ばしながら」別名の正規化文字列と
        # 一致するか調べる。
        matched = _match_leader_at(src, i)
        if matched is not None:
            alias_norm, L, consumed = matched
            # 連続回数をカウント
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

        # --- 未知トークン ---
        raise LexError(f"未知のトークン {ch!r}", start_line, start_col, ch)

    tokens.append(Token("EOF", None, line, col, ""))
    return tokens


def _match_leader_at(src: str, i: int):
    """
    位置 i から指導者名を最長一致で探す。
    空白を飛ばしながら正規化文字列と比較する。
    戻り値: (正規化別名, 指導者dict, 消費した元文字数) or None
    """
    n = len(src)
    # 最長一致用に長い順
    for alias_norm, L in _NORM_ALIAS_LIST:
        # src[i:] から空白を飛ばしながら alias_norm と一致するか調べる
        pos = i
        matched_len = 0
        ok = True
        for ch_norm in alias_norm:
            # 空白をスキップ
            while pos < n and src[pos].isspace():
                pos += 1
            if pos >= n:
                ok = False
                break
            # 1文字を正規化して比較
            c = unicodedata.normalize("NFKC", src[pos]).lower()
            if c != ch_norm:
                ok = False
                break
            pos += 1
            matched_len += 1
        if ok:
            return alias_norm, L, pos - i
    return None


# ===== 動作確認用 =====

if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("usage: python lexer.py <file.ussr>")
        sys.exit(1)

    src = open(sys.argv[1], encoding="utf-8").read()
    try:
        toks = tokenize(src)
    except LexError as e:
        print(e.format(), file=sys.stderr)
        sys.exit(1)

    for t in toks:
        if t.kind == "LEADER":
            L, count = t.value
            year = L["start"] + count - 1
            print(f"{t.line}:{t.col}  LEADER  {L['name']}×{count} (年{year})  raw={t.raw!r}")
        elif t.kind == "EOF":
            print(f"{t.line}:{t.col}  EOF")
        else:
            print(f"{t.line}:{t.col}  {t.kind}  {t.value!r}  raw={t.raw!r}")