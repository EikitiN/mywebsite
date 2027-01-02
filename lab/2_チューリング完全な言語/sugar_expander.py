#!/usr/bin/env python3
# sugar_expander.py - AST → プリミティブ列の展開器
# ラベル生成 + 2パス解決

import sugar_config as C
from sugar_parser import (
    Program, Block, VarDecl, Assign, If, While, For, Break, Continue,
    FuncDef, Return, ExprStmt, IntLit, StrLit, BoolLit, Ident, LeaderOp,
    BinOp, UnaryOp, Call, ArrayLit, Index, IndexAssign,
)
from parser_postfix import YEAR_TABLE
from vm import VMError


class Expander:
    def __init__(self):
        self.code = []          # 命令列（要素は str | tuple | ラベル参照）
        self.labels = {}        # ラベル名 → 命令列インデックス
        self.label_counter = 0
        self.loop_stack = []    # (break_label, continue_label)
        self.func_labels = {}   # 関数名 → ラベル
        self.pending_label_refs = []  # (index, label_name) を後で解決

    def new_label(self, prefix="L"):
        self.label_counter += 1
        return f"{prefix}_{self.label_counter}"

    def emit(self, op):
        self.code.append(op)
        return len(self.code) - 1

    def emit_label(self, name):
        self.labels[name] = len(self.code)

    def emit_push_label(self, name):
        """ラベル番地を積む命令（後で解決）"""
        idx = len(self.code)
        self.code.append(("push_label", name))
        self.pending_label_refs.append((idx, name))

    def resolve_labels(self):
        """2パス目: ("push_label", name) を ("push", addr) に解決"""
        for idx, name in self.pending_label_refs:
            if name not in self.labels:
                raise VMError("stalin", f"未定義ラベル {name}")
            self.code[idx] = ("push", self.labels[name])
        self.pending_label_refs = []

    # --- トップレベル ---
    '''
    def expand_program(self, program: Program):
        for stmt in program.stmts:
            self.expand_stmt(stmt)
        self.resolve_labels()
        return self.code, self.labels
    def expand_program(self, program: Program):
        # まず関数定義のラベルを登録
        for stmt in program.stmts:
            if isinstance(stmt, FuncDef):
                L = self.new_label(f"func_{stmt.name}")
                self.func_labels[stmt.name] = L
        # メイン処理を展開
        for stmt in program.stmts:
            if not isinstance(stmt, FuncDef):
                self.expand_stmt(stmt)
        # 関数定義を展開
        for stmt in program.stmts:
            if isinstance(stmt, FuncDef):
                self.expand_funcdef(stmt)
        self.resolve_labels()
        return self.code, self.labels
    '''
    def expand_program(self, program: Program):
        # 関数ラベルの登録
        for stmt in program.stmts:
            if isinstance(stmt, FuncDef):
                L = self.new_label(f"func_{stmt.name}")
                self.func_labels[stmt.name] = L
        # メイン処理を展開
        for stmt in program.stmts:
            if not isinstance(stmt, FuncDef):
                self.expand_stmt(stmt)
        # ★ メイン処理の末尾に halt を挿入
        self.emit("halt")
        # 関数定義を展開
        for stmt in program.stmts:
            if isinstance(stmt, FuncDef):
                self.expand_funcdef(stmt)
        self.resolve_labels()
        return self.code, self.labels

    # --- 文 ---
    VALUE_DISCARDING_FUNCS = {
        C.KW_PRINT, C.KW_PRINTLN, C.KW_EXIT, C.KW_ASSERT, C.KW_DEBUG,
    }
    def expand_stmt(self, stmt):
        if isinstance(stmt, VarDecl):
            self.expand_var_decl(stmt)
        elif isinstance(stmt, Assign):
            self.expand_assign(stmt)
        elif isinstance(stmt, If):
            self.expand_if(stmt)
        elif isinstance(stmt, While):
            self.expand_while(stmt)
        elif isinstance(stmt, For):
            self.expand_for(stmt)
        elif isinstance(stmt, Break):
            self.expand_break()
        elif isinstance(stmt, Continue):
            self.expand_continue()
        elif isinstance(stmt, FuncDef):
            self.expand_funcdef(stmt)
        elif isinstance(stmt, Return):
            self.expand_return(stmt)
        elif isinstance(stmt, ExprStmt):
            if isinstance(stmt.expr, Assign):
                self.expand_stmt(stmt.expr)
            elif isinstance(stmt.expr, Call) and stmt.expr.name in self.VALUE_DISCARDING_FUNCS:
                self.expand_expr(stmt.expr)  # drop なし
            else:
                self.expand_expr(stmt.expr)
                self.emit("drop")
        elif isinstance(stmt, IndexAssign):
            self.expand_index_assign(stmt)
        else:
            raise VMError("stalin", f"未対応の文 {type(stmt).__name__}")

    def expand_var_decl(self, stmt: VarDecl):
        if stmt.init is not None:
            self.expand_expr(stmt.init)
        else:
            self.emit(("push", 0))
        self.emit(("push_str", stmt.name))
        self.emit("store")

    def expand_assign(self, stmt: Assign):
        self.expand_expr(stmt.value)
        self.emit(("push_str", stmt.name))
        self.emit("store")

    def expand_if(self, stmt: If):
        L_else = self.new_label("else")
        L_end = self.new_label("endif")
        # 番地を先に積む → 条件を評価 → jz
        self.emit_push_label(L_else)
        self.expand_expr(stmt.cond)
        self.emit("jz")
        # then
        self.expand_block(stmt.then)
        if stmt.else_ is not None:
            self.emit_push_label(L_end)
            self.emit("jmp")
            self.emit_label(L_else)
            self.expand_block(stmt.else_)
            self.emit_label(L_end)
        else:
            self.emit_label(L_else)

    def expand_while(self, stmt: While):
        L_loop = self.new_label("while")
        L_end = self.new_label("endwhile")
        self.emit_label(L_loop)
        self.emit_push_label(L_end)
        self.expand_expr(stmt.cond)
        self.emit("jz")
        self.loop_stack.append((L_end, L_loop))
        self.expand_block(stmt.body)
        self.loop_stack.pop()
        self.emit_push_label(L_loop)
        self.emit("jmp")
        self.emit_label(L_end)
    '''
    def expand_for(self, stmt: For):
        L_loop = self.new_label("for")
        L_end = self.new_label("endfor")
        L_cont = self.new_label("continue")
        if stmt.init is not None:
            self.expand_stmt(stmt.init)
        self.emit_label(L_loop)
        self.emit_push_label(L_end)
        self.expand_expr(stmt.cond)
        self.emit("jz")
        self.loop_stack.append((L_end, L_cont))
        self.expand_block(stmt.body)
        self.loop_stack.pop()
        self.emit_label(L_cont)
        if isinstance(stmt.step, (Assign, ExprStmt)):
            self.expand_stmt(stmt.step)
        else:
            self.expand_expr(stmt.step)
            self.emit("drop")
        self.emit_push_label(L_loop)
        self.emit("jmp")
        self.emit_label(L_end)
    '''
    def expand_for(self, stmt: For):
        L_loop = self.new_label("for")
        L_end = self.new_label("endfor")
        L_cont = self.new_label("continue")
        if stmt.init is not None:
            self.expand_stmt(stmt.init)
        self.emit_label(L_loop)
        # 番地を先に積む → 条件評価 → jz
        self.emit_push_label(L_end)
        self.expand_expr(stmt.cond)
        self.emit("jz")
        self.loop_stack.append((L_end, L_cont))
        self.expand_block(stmt.body)
        self.loop_stack.pop()
        self.emit_label(L_cont)
        # step は文として処理（Assign / ExprStmt 両対応）
        if isinstance(stmt.step, (Assign, ExprStmt)):
            self.expand_stmt(stmt.step)
        elif isinstance(stmt.step, Call) and stmt.step.name in VALUE_DISCARDING_FUNCS:
            self.expand_expr(stmt.step)
        else:
            self.expand_expr(stmt.step)
            self.emit("drop")
        self.emit_push_label(L_loop)
        self.emit("jmp")
        self.emit_label(L_end)

    def expand_break(self):
        if not self.loop_stack:
            raise VMError("stalin", "break がループ外")
        L_break, _ = self.loop_stack[-1]
        self.emit_push_label(L_break)
        self.emit("jmp")

    def expand_continue(self):
        if not self.loop_stack:
            raise VMError("stalin", "continue がループ外")
        _, L_cont = self.loop_stack[-1]
        self.emit_push_label(L_cont)
        self.emit("jmp")
    '''
    def expand_funcdef(self, stmt: FuncDef):
        # 関数ラベルを登録
        if stmt.name not in self.func_labels:
            L = self.new_label(f"func_{stmt.name}")
            self.func_labels[stmt.name] = L
        L = self.func_labels[stmt.name]
        self.emit_label(L)
        # 引数をローカル変数に取り込む（逆順）
        for p in reversed(stmt.params):
            self.emit(("push_str", p))
            self.emit("store")
        # 本体
        self.expand_block(stmt.body)
        # 末尾に ret
        self.emit("ret")
    '''
    def expand_funcdef(self, stmt: FuncDef):
        L = self.func_labels[stmt.name]
        self.emit_label(L)
        for p in reversed(stmt.params):
            self.emit(("push_str", p))
            self.emit("store")
        self.expand_block(stmt.body)
        self.emit("ret")

    def expand_return(self, stmt: Return):
        if stmt.value is not None:
            self.expand_expr(stmt.value)
        else:
            self.emit(("push", 0))
        self.emit("ret")

    def expand_block(self, block: Block):
        for s in block.stmts:
            self.expand_stmt(s)

    # --- 式 ---
    def expand_expr(self, expr):
        if isinstance(expr, IntLit):
            self.emit(("push", expr.value))
        elif isinstance(expr, StrLit):
            self.emit(("push_str", expr.value))
        elif isinstance(expr, BoolLit):
            self.emit(("push", 1 if expr.value else 0))
        elif isinstance(expr, Ident):
            self.emit(("load", expr.name))
        elif isinstance(expr, LeaderOp):
            # 指導者名の連続 → プリミティブ（Phase 3 と同じ）
            L, count = expr.leader, expr.count
            key = (L["series"], count)
            if key not in YEAR_TABLE:
                raise VMError(L["series"], f"連続回数{count}が範囲外(1..{L['years']})")
            op = YEAR_TABLE[key]
            if op == "push":
                return
            self.emit(op)
        elif isinstance(expr, BinOp):
            self.expand_binop(expr)
        elif isinstance(expr, UnaryOp):
            self.expand_unary(expr)
        elif isinstance(expr, Call):
            self.expand_call(expr)
        elif isinstance(expr, ArrayLit):
            self.expand_array(expr)
        elif isinstance(expr, Index):
            self.expand_expr(expr.target)
            self.expand_expr(expr.index)
            self.emit("aget")
        else:
            raise VMError("stalin", f"未対応の式 {type(expr).__name__}")
    '''
    def expand_binop(self, expr: BinOp):
        op = expr.op
        # 短絡評価
        if op == C.OP_AND:
            L_false = self.new_label("and_false")
            L_end = self.new_label("and_end")
            self.expand_expr(expr.left)
            self.emit("dup")  # 条件を複製
            self.emit("jz")  # → L_false へ（要: 番地を積む）
            # すみません、短絡評価は複雑なので Phase 4 では非短絡で実装
            # → 以下、非短絡版に修正
            pass
        # 非短絡版: 両辺を評価してから演算
        self.expand_expr(expr.left)
        self.expand_expr(expr.right)
        if op in C.OP_TO_PRIM:
            self.emit(C.OP_TO_PRIM[op])
        elif op == C.OP_LE:
            self.emit("gt"); self.emit("not")
        elif op == C.OP_GE:
            self.emit("lt"); self.emit("not")
        elif op == C.OP_AND:
            self.emit("and")
        elif op == C.OP_OR:
            self.emit("or")
        else:
            raise VMError("stalin", f"未対応の演算子 {op}")
    '''
    def expand_binop(self, expr: BinOp):
        op = expr.op
        self.expand_expr(expr.left)
        self.expand_expr(expr.right)
        if op in C.OP_TO_PRIM:
            self.emit(C.OP_TO_PRIM[op])
        elif op == C.OP_LE:
            self.emit("gt"); self.emit("not")
        elif op == C.OP_GE:
            self.emit("lt"); self.emit("not")
        elif op == C.OP_AND:
            self.emit("and")
        elif op == C.OP_OR:
            self.emit("or")
        else:
            raise VMError("stalin", f"未対応の演算子 {op}")
    def expand_unary(self, expr: UnaryOp):
        self.expand_expr(expr.operand)
        if expr.op == C.OP_NOT:
            self.emit("not")
        elif expr.op == C.OP_SUB:
            self.emit(("push", -1))
            self.emit("mul")
        else:
            raise VMError("stalin", f"未対応の単項演算子 {expr.op}")

    def expand_call(self, expr: Call):
        # 標準ライブラリの糖衣
        name = expr.name
        if name == C.KW_PRINT:
            self.expand_expr(expr.args[0])
            self.emit("str")
            self.emit("puts")
            return
        if name == C.KW_PRINTLN:
            self.expand_expr(expr.args[0])
            self.emit("str")
            self.emit("puts")
            self.emit(("push_str", "\n"))
            self.emit("puts")
            return
        if name == C.KW_INPUT:
            self.emit("gets")
            return
        if name == C.KW_LEN:
            self.expand_expr(expr.args[0])
            self.emit("len")
            return
        if name == C.KW_STR:
            self.expand_expr(expr.args[0])
            self.emit("str")
            return
        if name == C.KW_INT:
            self.expand_expr(expr.args[0])
            self.emit("int")
            return
        if name == C.KW_EXIT:
            self.emit("exit")
            return
        if name == C.KW_ASSERT:
            self.expand_expr(expr.args[0])
            self.emit("assert")
            return
        if name == C.KW_DEBUG:
            self.expand_expr(expr.args[0])
            self.emit("debug")
            return
        # ユーザー定義関数
        if name in self.func_labels:
            for a in expr.args:
                self.expand_expr(a)
            self.emit_push_label(self.func_labels[name])
            self.emit("call")
            return
        raise VMError("stalin", f"未定義関数 {name}")

    def expand_array(self, expr: ArrayLit):
        n = len(expr.elements)
        self.emit(("push", n))
        self.emit("array")
        for i, e in enumerate(expr.elements):
            self.emit("dup")
            self.emit(("push", i))
            self.expand_expr(e)
            self.emit("aset")
    def expand_index_assign(self, stmt: IndexAssign):
        # aset は「値、インデックス、配列」の順でスタックに積む必要があるか確認
        # op_aset: val = pop(); idx = pop(); arr = pop()
        # → スタックは [arr, idx, val] の順（arr が下、val が上）
        self.expand_expr(stmt.target)   # arr
        self.expand_expr(stmt.index)    # idx
        self.expand_expr(stmt.value)    # val
        self.emit("aset")