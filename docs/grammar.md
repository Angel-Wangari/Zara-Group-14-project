# Zara Language Grammar Specification

## 1. Overview
Zara is a statically typed, imperative, and object-oriented programming language supporting primitive types (`int`, `float`, `string`), collection types (`array`, `stack`), standard control flow (`if-else`, `do-while`, `for`), subprograms, and single-inheritance classes.

This document defines how Zara tokens may be arranged into valid programs using **Extended Backus-Naur Form (EBNF)**:
* `=` defines a grammar rule.
* `;` terminates a grammar rule.
* `|` denotes alternatives (OR).
* `{ ... }` denotes zero or more repetitions.
* `[ ... ]` denotes optional elements (zero or one).
* `( ... )` groups elements together.
* `"..."` denotes exact terminal keywords or symbols.

---

## 2. Lexical Building Blocks
This grammar treats tokens (defined in `src/lexer/tokens.py`) as atomic building blocks:
* **Keywords:** `int`, `float`, `string`, `array`, `stack`, `void`, `if`, `else`, `do`, `while`, `for`, `func`, `return`, `class`, `extends`, `new`, `this`, `super`, `public`, `private`.
* **Value & Name Tokens:** `ID` (identifiers), `INT_LIT`, `FLOAT_LIT`, `STRING_LIT`.
* **Operators:** `=`, `*`, `/`, `-`, `>`, `==`.
* **Delimiters:** `;`, `,`, `.`, `(`, `)`, `{`, `}`, `[`, `]`.

---

## 3. Program Structure
A Zara program consists of zero or more top-level declarations (classes, subprograms, or global variables). Execution begins at `func void main()`.

```ebnf
program        = { class_decl | func_decl | var_decl } ;
block          = "{" { statement } "}" ;
```

---

## 4. Declarations
All variables must be explicitly typed upon declaration. Primitives may be optionally initialized; arrays may optionally declare a fixed integer size; stacks are dynamically sized. A variable may also be declared with a user-defined class as its type.

```ebnf
var_decl       = primitive_decl | object_decl | array_decl | stack_decl ;

primitive_decl = primitive_type , ID , [ "=" , expression ] , ";" ;
primitive_type = "int" | "float" | "string" ;

object_decl    = ID , ID , [ "=" , expression ] , ";" ;

array_decl     = "array" , ID , [ "[" , INT_LIT , "]" ] , ";" ;
stack_decl     = "stack" , ID , ";" ;

type           = primitive_type | "array" | "stack" | ID ;
return_type    = type | "void" ;
```

In an `object_decl` the first `ID` is the class name and the second is the variable name, for example `SportsCar car = new SportsCar();` or `Vehicle v;`. A statement that starts with two identifiers in a row is always an `object_decl`, so it never clashes with an expression or assignment statement.

## 5. Expressions
Zara supports six operators ordered from **lowest to highest precedence**. Unary minus binds tighter than all binary operators. Parentheses `( )` may be used to override precedence.

| Precedence | Operators | Description | Associativity |
| :--- | :--- | :--- | :--- |
| 1 (Lowest) | `=` | Assignment | Right-to-Left |
| 2 | `==` | Equality Comparison | Left-to-Right |
| 3 | `>` | Greater Than Comparison | Left-to-Right |
| 4 | `-` | Subtraction | Left-to-Right |
| 5 | `*`, `/` | Multiplication, Division | Left-to-Right |
| 6 (Highest) | `-` (unary) | Negation | Right-to-Left |

```ebnf
expression     = assignment ;
assignment     = equality | ( target , "=" , assignment ) ;
target         = ( ID | "this" | "super" ) , { "[" , expression , "]" | "." , ID } ;

equality       = relational , { "==" , relational } ;
relational     = additive , { ">" , additive } ;
additive       = multiplicative , { "-" , multiplicative } ;
multiplicative = unary , { ( "*" | "/" ) , unary } ;
unary          = "-" , unary | postfix ;

postfix        = primary , { "[" , expression , "]"
                           | "." , ID
                           | "(" , [ arg_list ] , ")" } ;

primary        = INT_LIT
               | FLOAT_LIT
               | STRING_LIT
               | ID
               | "this"
               | "super"
               | obj_creation
               | "(" , expression , ")" ;

obj_creation   = "new" , ID , "(" , [ arg_list ] , ")" ;
field_access   = ( ID | "this" | "super" ) , "." , ID ;
method_call    = ( ID | "this" | "super" ) , "." , ID , "(" , [ arg_list ] , ")" ;
```

Array access `a[i]`, member access `obj.field`, and function/method calls `f(x)` / `obj.m(x)` are all handled by the `postfix` rule.

### Bottom-up parser conflict resolution

The original SLR table had three conflicts:

* **Shift/reduce on `;`:** after `postfix "=" expression`, the parser can shift
  the semicolon to finish `assign_stmt`, or reduce the input to an assignment
  expression that can begin `expr_stmt`. The ACTION table resolves this by
  preferring **shift**, yielding the direct `AssignStmt` form.
* **Reduce/reduce on `.` and `[`:** an identifier could reduce as either
  `target` (for an assignment left side) or `primary` (for an expression), and
  both paths could continue with member or index access. The bottom-up grammar
  now uses `postfix` for both expressions and assignment left sides, removing
  these overlapping reductions. It then validates that an assignment target
  is a variable, member access, or index access; calls and other non-assignable
  expressions are rejected.

After this factoring, the generated table reports only the semicolon
shift/reduce conflict described above.

---

## 6. Statements
Statements appear inside blocks and control execution flow.

```ebnf
statement      = var_decl
               | assign_stmt
               | expr_stmt
               | if_stmt
               | do_while_stmt
               | for_stmt
               | return_stmt
               | block ;

assign_stmt    = target , "=" , expression , ";" ;
expr_stmt      = expression , ";" ;

if_stmt        = "if" , "(" , expression , ")" , block , [ "else" , block ] ;

do_while_stmt  = "do" , block , "while" , "(" , expression , ")" , ";" ;

for_stmt       = "for" , "(" , for_init , [ expression ] , ";" , [ for_update ] , ")" , block ;
for_init       = primitive_decl | assign_stmt | ";" ;
for_update     = target , "=" , expression ;

return_stmt    = "return" , [ expression ] , ";" ;
```

---

## 7. Subprograms
Subprograms include standalone functions (at global scope) and methods (inside class bodies). Both use the `func` keyword.

```ebnf
func_decl      = "func" , return_type , ID , "(" , [ param_list ] , ")" , block ;
param_list     = param , { "," , param } ;
param          = type , ID ;

arg_list       = expression , { "," , expression } ;
```

---

## 8. Classes
Zara supports single inheritance via the `extends` keyword. Class bodies contain field declarations and method definitions, each with an optional `public` or `private` access modifier (defaulting to `public` when omitted).

```ebnf
class_decl     = "class" , ID , [ inheritance ] , "{" , { class_member } , "}" ;
inheritance    = "extends" , ID ;
class_member   = [ access_mod ] , ( field_decl | method_decl ) ;
access_mod     = "public" | "private" ;

field_decl     = var_decl ;
method_decl    = func_decl ;
```

### Accessing Members & Instantiating Objects
* **Object creation:** `new ClassName(arg1, arg2)` (e.g., `SportsCar car = new SportsCar();`)
* **Field access:** `obj.field`, `this.field`, `super.field`
* **Field assignment:** `obj.field = value;`, `this.field = value;`, `super.field = value;`
* **Method call:** `obj.method(args)`, `this.method(args)`, `super.method(args)`

---

## 9. Example Programs

### Snippet 1: Data Types, Subprograms, and Conditionals
```text
int globalLimit = 100;
float discount = 0.15;
string currency = "KES";
array prices;
stack history;

func float applyDiscount(float amount, int count) {
    float total = amount * count;
    if (total > globalLimit) {
        total = total - (total * discount);
    }
    return total;
}

func void main() {
    prices = 250;
    float finalBill = applyDiscount(prices, 2);
}
```

### Snippet 2: Loops (`do-while` and `for`)
```text
func void runLoops() {
    int counter = 5;

    do {
        counter = counter - 1;
    } while (counter > 0);

    for (int i = 10; i > 0; i = i - 2) {
        if (i == 4) {
            counter = i;
        }
    }
}
```

### Snippet 3: Classes, Inheritance, and Objects
```text
class Vehicle {
    int speed = 60;

    func int travelTime(int distance) {
        return distance / speed;
    }
}

class SportsCar extends Vehicle {
    int turboBoost = 2;

    func int fastTravel(int distance) {
        int boostedSpeed = speed * turboBoost;
        return distance / boostedSpeed;
    }
}

func void main() {
    SportsCar car = new SportsCar();
    int time = car.fastTravel(240);
}
```