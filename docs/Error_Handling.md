# Zara Compiler — Error Handling & Recovery Verification (Week 11)

- Branch: `week11-barongo-error-samples`
- Command: `PYTHONPATH="src;." python -m src.main <sample>`

| Sample | Phase(s) | Scenarios |
|---|---|---|
| `samples/errors/01_lexical_errors.zara` | Lexical | Illegal characters (`@`, `$`), malformed float (`3.14.15`), unterminated string |
| `samples/errors/02_syntax_errors.zara` | Syntax | Missing `)` in function header, missing `;`, malformed `if` header, malformed `for` header |
| `samples/errors/03_semantic_errors.zara` | Semantic | Missing parent class (`Ghost`), `int - string`, duplicate `x`, undeclared `unknown_var`, wrong arg count, missing method `fly` |
| `samples/errors/04_multi_error.zara` | Multi-phase | Illegal char (`@`), missing `;`, type mismatch, undeclared variable, unterminated string |

## `samples/errors/01_lexical_errors.zara` (Lexical)
**Expected:** Illegal characters (`@`, `$`), malformed float (`3.14.15`), unterminated string

**Actual Output:**
```text
Lexical errors:
lexical error [LexicalError] at line 2, column 16: Illegal character '@'
lexical error [LexicalError] at line 3, column 20: Malformed number literal '3.14.15'
lexical error [LexicalError] at line 4, column 23: Unterminated string literal
lexical error [LexicalError] at line 5, column 9: Illegal character '$'
```

## `samples/errors/02_syntax_errors.zara` (Syntax)
**Expected:** Missing `)` in function header, missing `;`, malformed `if` header, malformed `for` header

**Actual Output:**
```text
Lexical analysis completed.

Syntax analysis (AST): samples\errors\02_syntax_errors.zara
-----------------------------------------------------------------
Syntax errors:
syntax error [ParseError] at line 1, column 23: Expected ')' after function parameters
syntax error [ParseError] at line 3, column 5: Expected ';' after variable declaration
syntax error [ParseError] at line 5, column 5: Unexpected token '}' at top level
syntax error [ParseError] at line 6, column 21: Unexpected token 'i' at top level
syntax error [ParseError] at line 8, column 5: Unexpected token '}' at top level
syntax error [ParseError] at line 10, column 1: Unexpected token '}' at top level
```

## `samples/errors/03_semantic_errors.zara` (Semantic)
**Expected:** Missing parent class (`Ghost`), `int - string`, duplicate `x`, undeclared `unknown_var`, wrong arg count, missing method `fly`

**Actual Output:**
```text
Lexical analysis completed.

Syntax analysis (AST): samples\errors\03_semantic_errors.zara
-----------------------------------------------------------------
Program
  declarations:
    ClassDecl
      name: IDENTIFIER('Animal')
      members:
        VarDecl
          var_type: INT('int')
          name: IDENTIFIER('legs')
    ClassDecl
      name: IDENTIFIER('Dog')
      parent: IDENTIFIER('Ghost')
      members:
        FuncDecl
          return_type: VOID('void')
          name: IDENTIFIER('bark')
          params: []
          body:
            Block
              statements: []
    FuncDecl
      return_type: INT('int')
      name: IDENTIFIER('subtract')
      params:
        Param
          param_type: INT('int')
          name: IDENTIFIER('a')
        Param
          param_type: INT('int')
          name: IDENTIFIER('b')
      body:
        Block
          statements:
            ReturnStmt
              value:
                BinaryExpr
                  left:
                    VariableExpr
                      name: 'a'
                      token: IDENTIFIER('a')
                  operator: MINUS('-')
                  right:
                    VariableExpr
                      name: 'b'
                      token: IDENTIFIER('b')
              token: RETURN('return')
    FuncDecl
      return_type: VOID('void')
      name: IDENTIFIER('main')
      params: []
      body:
        Block
          statements:
            VarDecl
              var_type: INT('int')
              name: IDENTIFIER('x')
              initializer:
                BinaryExpr
                  left:
                    LiteralExpr
                      value: 1
                      token: INT_LIT('1')
                  operator: MINUS('-')
                  right:
                    LiteralExpr
                      value: 'two'
                      token: STRING_LIT('"two"')
            VarDecl
              var_type: INT('int')
              name: IDENTIFIER('x')
              initializer:
                LiteralExpr
                  value: 20
                  token: INT_LIT('20')
            VarDecl
              var_type: INT('int')
              name: IDENTIFIER('y')
              initializer:
                BinaryExpr
                  left:
                    VariableExpr
                      name: 'unknown_var'
                      token: IDENTIFIER('unknown_var')
                  operator: MINUS('-')
                  right:
                    LiteralExpr
                      value: 1
                      token: INT_LIT('1')
            VarDecl
              var_type: INT('int')
              name: IDENTIFIER('z')
              initializer:
                CallExpr
                  callee:
                    VariableExpr
                      name: 'subtract'
                      token: IDENTIFIER('subtract')
                  arguments:
                    LiteralExpr
                      value: 1
                      token: INT_LIT('1')
                  token: LPAREN('(')
            VarDecl
              var_type: IDENTIFIER('Animal')
              name: IDENTIFIER('pet')
              initializer:
                NewExpr
                  class_name: IDENTIFIER('Animal')
                  arguments: []
            ExprStmt
              expression:
                CallExpr
                  callee:
                    MemberExpr
                      obj:
                        VariableExpr
                          name: 'pet'
                          token: IDENTIFIER('pet')
                      member: IDENTIFIER('fly')
                  arguments: []
                  token: LPAREN('(')
-----------------------------------------------------------------
Syntax analysis completed.

Semantic analysis: samples\errors\03_semantic_errors.zara
-----------------------------------------------------------------
Semantic errors:
semantic error [UnknownParentClassError] at line 5, column 19: Unknown parent class 'Ghost'
semantic error [TypeMismatchError] at line 14, column 15: Type mismatch in arithmetic: expected numeric operands, got integer and string
semantic error [RedeclarationError] at line 15, column 9: Redeclaration of symbol 'x' (previously declared at line 14)
semantic error [UndeclaredSymbolError] at line 16, column 13: Undeclared symbol 'unknown_var'
semantic error [FunctionValidationError] at line 17, column 21: Function 'subtract' expects 2 argument(s), got 1
semantic error [InvalidMemberAccessError] at line 19, column 9: Class 'Animal' has no accessible member 'fly'
```

## `samples/errors/04_multi_error.zara` (Multi-phase)
**Expected:** Illegal char (`@`), missing `;`, type mismatch, undeclared variable, unterminated string

**Actual Output:**
```text
Lexical errors:
lexical error [LexicalError] at line 2, column 18: Illegal character '@'
lexical error [LexicalError] at line 6, column 16: Unterminated string literal
```
