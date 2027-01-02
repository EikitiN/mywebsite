#!/usr/bin/env python3
# sugar_parser.py - 中置糖衣の再帰下降パーサ
# トークン列 → AST

from dataclasses import dataclass, field
from typing import Any

import sugar_config as C
from sugar_lexer import Token, tokenize, SugarLexError


# ===== AST ノード =====

@dataclass
class Program:
    stmts: list

@dataclass
class Block:
    stmts: list

@dataclass
class VarDecl:
    name: str
    init: Any  # Expr or None

@dataclass
class Assign:
    name: str
    value: Any

@dataclass
class If:
    cond: Any
    then: Block
    else_: Any  # Block or None

@dataclass
class While:
    cond: Any
    body: Block

@dataclass
class For:
    init: Any
    cond: Any
    step: Any
    body: Block

@dataclass
class Break:
    pass

@dataclass
class Continue:
    pass

@dataclass
class FuncDef:
    name: str
    params: list[str]
    body: Block

@dataclass
class Return:
    value: Any  # Expr or None

@dataclass
class ExprStmt:
    expr: Any

@dataclass
class IntLit:
    value: int

@dataclass
class StrLit:
    value: str

@dataclass
class BoolLit:
    value: bool

@dataclass
class Ident:
    name: str

@dataclass
class LeaderOp:
    leader: dict
    count: int

@dataclass
class BinOp:
    op: str
    left: Any
    right: Any

@dataclass
class UnaryOp:
    op: str
    operand: Any

@dataclass
class Call:
    name: str
    args: list

@dataclass
class ArrayLit:
    elements: list

@dataclass
class Index:
    target: Any   # 配列（Ident や Index や Call など）
    index: Any    # 添字（式）

@dataclass
class IndexAssign:
    target: Any   # 配列
    index: Any    # 添字
    value: Any    # 代入する値

class ParseError(Exception):
    def __init__(self, msg, line=0, col=0, raw=""):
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


class Parser:
    def __init__(self, tokens: list[Token]):
        self.tokens = tokens
        self.pos = 0

    def peek(self, k=0):
        idx = self.pos + k
        if idx >= len(self.tokens):
            return self.tokens[-1]
        return self.tokens[idx]

    def advance(self):
        t = self.peek()
        self.pos += 1
        return t

    def expect(self, kind, value=None):
        t = self.peek()
        if t.kind != kind or (value is not None and t.value != value):
            raise ParseError(
                f"{kind} {value!r} を期待したが {t.kind} {t.value!r} だった",
                t.line, t.col, t.raw
            )
        return self.advance()

    def match(self, kind, value=None):
        t = self.peek()
        if t.kind == kind and (value is None or t.value == value):
            self.advance()
            return True
        return False

    # --- program ---
    def parse_program(self) -> Program:
        stmts = []
        while self.peek().kind != "EOF":
            stmts.append(self.parse_statement())
        return Program(stmts)

    # --- statement ---
    def parse_statement(self):
        t = self.peek()

        # var
        if t.kind == "KW" and t.value == C.KW_VAR:
            return self.parse_var_decl()

        # if
        if t.kind == "KW" and t.value == C.KW_IF:
            return self.parse_if()

        # while
        if t.kind == "KW" and t.value == C.KW_WHILE:
            return self.parse_while()

        # for
        if t.kind == "KW" and t.value == C.KW_FOR:
            return self.parse_for()

        # break / continue
        if t.kind == "KW" and t.value == C.KW_BREAK:
            self.advance()
            self.expect("PUNCT", C.PUNCT_SEMI)
            return Break()
        if t.kind == "KW" and t.value == C.KW_CONTINUE:
            self.advance()
            self.expect("PUNCT", C.PUNCT_SEMI)
            return Continue()

        # function
        if t.kind == "KW" and t.value == C.KW_FUNCTION:
            return self.parse_function()

        # return
        if t.kind == "KW" and t.value == C.KW_RETURN:
            return self.parse_return()

        # 式文（代入 or 式）
        expr = self.parse_expr()
        if self.peek().kind == "OP" and self.peek().value == C.OP_ASSIGN:
            self.advance()
            value = self.parse_expr()
            self.expect("PUNCT", C.PUNCT_SEMI)
            if isinstance(expr, Ident):
                return Assign(expr.name, value)
            elif isinstance(expr, Index):
                return IndexAssign(expr.target, expr.index, value)
            else:
                raise ParseError("代入の左辺が不正", ...)
        # i++ / i-- は parse_primary が Assign を返す
        if isinstance(expr, Assign):
            self.expect("PUNCT", C.PUNCT_SEMI)
            return expr
        # 関数呼び出し文
        self.expect("PUNCT", C.PUNCT_SEMI)
        return ExprStmt(expr)

    # --- var ---
    def parse_var_decl(self):
        self.advance()  # var
        name_tok = self.expect("IDENT")
        init = None
        if self.match("OP", C.OP_ASSIGN):
            init = self.parse_expr()
        self.expect("PUNCT", C.PUNCT_SEMI)
        return VarDecl(name_tok.value, init)

    # --- if ---
    def parse_if(self):
        self.advance()  # if
        self.expect("PUNCT", C.PUNCT_LPAREN)
        cond = self.parse_expr()
        self.expect("PUNCT", C.PUNCT_RPAREN)
        then = self.parse_block()
        else_ = None
        if self.peek().kind == "KW" and self.peek().value == C.KW_ELSE:
            self.advance()
            else_ = self.parse_block()
        return If(cond, then, else_)

    # --- while ---
    def parse_while(self):
        self.advance()  # while
        self.expect("PUNCT", C.PUNCT_LPAREN)
        cond = self.parse_expr()
        self.expect("PUNCT", C.PUNCT_RPAREN)
        body = self.parse_block()
        return While(cond, body)

    # --- for ---
    def parse_for(self):
        self.advance()  # for
        self.expect("PUNCT", C.PUNCT_LPAREN)
        # init: var x = e; | x = e; | 空
        if self.peek().kind == "KW" and self.peek().value == C.KW_VAR:
            init = self.parse_var_decl()  # セミコロン込み
        elif self.peek().kind == "PUNCT" and self.peek().value == C.PUNCT_SEMI:
            init = None
            self.advance()
        else:
            # x = e;
            expr = self.parse_expr()
            if isinstance(expr, Ident) and self.peek().kind == "OP" and self.peek().value == C.OP_ASSIGN:
                self.advance()
                value = self.parse_expr()
                init = Assign(expr.name, value)
            else:
                init = ExprStmt(expr)
            self.expect("PUNCT", C.PUNCT_SEMI)
        # cond
        cond = self.parse_expr()
        self.expect("PUNCT", C.PUNCT_SEMI)
        # step
        step = self.parse_expr()
        self.expect("PUNCT", C.PUNCT_RPAREN)
        body = self.parse_block()
        return For(init, cond, step, body)

    # --- function ---
    def parse_function(self):
        self.advance()  # function
        name_tok = self.expect("IDENT")
        self.expect("PUNCT", C.PUNCT_LPAREN)
        params = []
        if not (self.peek().kind == "PUNCT" and self.peek().value == C.PUNCT_RPAREN):
            while True:
                params.append(self.expect("IDENT").value)
                if not self.match("PUNCT", C.PUNCT_COMMA):
                    break
        self.expect("PUNCT", C.PUNCT_RPAREN)
        body = self.parse_block()
        return FuncDef(name_tok.value, params, body)

    # --- return ---
    def parse_return(self):
        self.advance()  # return
        if self.peek().kind == "PUNCT" and self.peek().value == C.PUNCT_SEMI:
            self.advance()
            return Return(None)
        value = self.parse_expr()
        self.expect("PUNCT", C.PUNCT_SEMI)
        return Return(value)

    # --- block ---
    def parse_block(self):
        self.expect("PUNCT", C.PUNCT_LBRACE)
        stmts = []
        while not (self.peek().kind == "PUNCT" and self.peek().value == C.PUNCT_RBRACE):
            if self.peek().kind == "EOF":
                raise ParseError("ブロックが閉じられていない", self.peek().line, self.peek().col)
            stmts.append(self.parse_statement())
        self.expect("PUNCT", C.PUNCT_RBRACE)
        return Block(stmts)

    # --- expr（優先順位付き） ---
    def parse_expr(self, min_prec=0):
        left = self.parse_unary()
        while True:
            t = self.peek()
            if t.kind != "OP" or t.value not in C.BINARY_OPS:
                break
            op = t.value
            prec, assoc = C.BINARY_OPS[op]
            if prec < min_prec:
                break
            self.advance()
            next_min = prec + 1 if assoc == "left" else prec
            right = self.parse_expr(next_min)
            left = BinOp(op, left, right)
        return left

    def parse_unary(self):
        t = self.peek()
        if t.kind == "OP" and t.value in C.UNARY_OPS:
            self.advance()
            operand = self.parse_unary()
            return UnaryOp(t.value, operand)
        return self.parse_primary()

    def parse_primary(self):
        t = self.peek()

        if t.kind == "INT":
            self.advance()
            return IntLit(t.value)

        if t.kind == "STR":
            self.advance()
            return StrLit(t.value)

        if t.kind == "KW" and t.value == C.KW_TRUE:
            self.advance()
            return BoolLit(True)
        if t.kind == "KW" and t.value == C.KW_FALSE:
            self.advance()
            return BoolLit(False)

        # ★ 標準ライブラリ関数（KW だが式として扱う）
        if t.kind == "KW" and t.value in (
            C.KW_PRINT, C.KW_PRINTLN, C.KW_INPUT, C.KW_LEN,
            C.KW_STR, C.KW_INT, C.KW_EXIT, C.KW_ASSERT, C.KW_DEBUG,
        ):
            self.advance()
            if self.peek().kind == "PUNCT" and self.peek().value == C.PUNCT_LPAREN:
                self.advance()
                args = []
                if not (self.peek().kind == "PUNCT" and self.peek().value == C.PUNCT_RPAREN):
                    while True:
                        args.append(self.parse_expr())
                        if not self.match("PUNCT", C.PUNCT_COMMA):
                            break
                self.expect("PUNCT", C.PUNCT_RPAREN)
                return Call(t.value, args)
            raise ParseError(f"{t.value} は関数呼び出しが必要", t.line, t.col, t.raw)

        if t.kind == "LEADER":
            self.advance()
            L, count = t.value
            return LeaderOp(L, count)

        if t.kind == "IDENT":
            self.advance()
            # 関数呼び出し or 識別子
            if self.peek().kind == "PUNCT" and self.peek().value == C.PUNCT_LPAREN:
                self.advance()
                args = []
                if not (self.peek().kind == "PUNCT" and self.peek().value == C.PUNCT_RPAREN):
                    while True:
                        args.append(self.parse_expr())
                        if not self.match("PUNCT", C.PUNCT_COMMA):
                            break
                self.expect("PUNCT", C.PUNCT_RPAREN)
                node = Call(t.value, args)
            elif self.peek().kind == "OP" and self.peek().value == C.OP_INC:
                self.advance()
                return Assign(t.value, BinOp(C.OP_ADD, Ident(t.value), IntLit(1)))
            elif self.peek().kind == "OP" and self.peek().value == C.OP_DEC:
                self.advance()
                return Assign(t.value, BinOp(C.OP_SUB, Ident(t.value), IntLit(1)))
            else:
                node = Ident(t.value)
            # ★ 添字アクセス（連続する [expr] を左結合でネスト）
            while self.peek().kind == "PUNCT" and self.peek().value == C.PUNCT_LBRACK:
                self.advance()
                idx = self.parse_expr()
                self.expect("PUNCT", C.PUNCT_RBRACK)
                node = Index(node, idx)
            return node

        if t.kind == "PUNCT" and t.value == C.PUNCT_LPAREN:
            self.advance()
            expr = self.parse_expr()
            self.expect("PUNCT", C.PUNCT_RPAREN)
            return expr

        if t.kind == "PUNCT" and t.value == C.PUNCT_LBRACK:
            self.advance()
            elems = []
            if not (self.peek().kind == "PUNCT" and self.peek().value == C.PUNCT_RBRACK):
                while True:
                    elems.append(self.parse_expr())
                    if not self.match("PUNCT", C.PUNCT_COMMA):
                        break
            self.expect("PUNCT", C.PUNCT_RBRACK)
            return ArrayLit(elems)

        raise ParseError(
            f"式が期待されたが {t.kind} {t.value!r} だった",
            t.line, t.col, t.raw
        )