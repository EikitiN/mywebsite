# ===== 制御構文 =====
KW_IF        = "if"
KW_ELSE      = "else"
KW_WHILE     = "while"
KW_FOR       = "for"
KW_BREAK     = "break"
KW_CONTINUE  = "continue"
KW_FUNCTION  = "function"
KW_RETURN    = "return"

# ===== データ・リテラル =====
KW_VAR       = "var"
KW_TRUE      = "true"
KW_FALSE     = "false"

# ===== 標準ライブラリ =====
KW_PRINT     = "print"
KW_PRINTLN   = "println"
KW_INPUT     = "input"
KW_LEN       = "len"
KW_RANGE     = "range"
KW_STR       = "str"
KW_INT       = "int"
KW_EXIT      = "exit"
KW_ASSERT    = "assert"
KW_DEBUG     = "debug"

# ===== 例外・モジュール =====
KW_TRY       = "try"
KW_CATCH     = "catch"
KW_THROW     = "throw"
KW_FINALLY   = "finally"
KW_IMPORT    = "import"
KW_EXPORT    = "export"
KW_HALT      = "halt"

# ===== 演算子 =====
OP_ADD       = "+"
OP_SUB       = "-"
OP_MUL       = "*"
OP_DIV       = "/"
OP_MOD       = "%"
OP_EQ        = "=="
OP_NE        = "!="
OP_LT        = "<"
OP_GT        = ">"
OP_LE        = "<="
OP_GE        = ">="
OP_AND       = "&&"
OP_OR        = "||"
OP_NOT       = "!"
OP_ASSIGN    = "="
OP_INC       = "++"
OP_DEC       = "--"

# ===== 区切り =====
PUNCT_LPAREN = "("
PUNCT_RPAREN = ")"
PUNCT_LBRACE = "{"
PUNCT_RBRACE = "}"
PUNCT_LBRACK = "["
PUNCT_RBRACK = "]"
PUNCT_SEMI   = ";"
PUNCT_COMMA  = ","

# ===== キーワード集合（パーサが使う） =====
KEYWORDS = {
    KW_IF, KW_ELSE, KW_WHILE, KW_FOR, KW_BREAK, KW_CONTINUE,
    KW_FUNCTION, KW_RETURN, KW_VAR, KW_TRUE, KW_FALSE,
    KW_PRINT, KW_PRINTLN, KW_INPUT, KW_LEN, KW_RANGE,
    KW_STR, KW_INT, KW_EXIT, KW_ASSERT, KW_DEBUG,
    KW_TRY, KW_CATCH, KW_THROW, KW_FINALLY, KW_IMPORT, KW_EXPORT, KW_HALT,
}

# ===== 演算子集合（優先順位付き） =====
# (演算子, 優先度, 結合性)  優先度は大きいほど高い
BINARY_OPS = {
    OP_OR:     (1, "left"),
    OP_AND:    (2, "left"),
    OP_EQ:     (3, "left"), OP_NE: (3, "left"),
    OP_LT:     (4, "left"), OP_GT: (4, "left"),
    OP_LE:     (4, "left"), OP_GE: (4, "left"),
    OP_ADD:    (5, "left"), OP_SUB: (5, "left"),
    OP_MUL:    (6, "left"), OP_DIV: (6, "left"), OP_MOD: (6, "left"),
}

UNARY_OPS = {OP_NOT, OP_SUB}  # 単項マイナスもここ

# ===== 展開先のプリミティブ名 =====
# 演算子 → プリミティブ命令名
OP_TO_PRIM = {
    OP_ADD: "add", OP_SUB: "sub", OP_MUL: "mul", OP_DIV: "div", OP_MOD: "mod",
    OP_EQ: "eq", OP_NE: "ne", OP_LT: "lt", OP_GT: "gt",
    # <= と >= は展開器で gt not / lt not に展開
    OP_NOT: "not",
}