# Zara Target Instruction Set Architecture

This document defines the assembly language emitted by the Zara code generator.
The target is a 32-bit, word-oriented register machine with a syntax similar to
MIPS assembly. All values occupy one 32-bit word unless explicitly stated
otherwise.

## 1. Registers

Only the following general-purpose registers are legal in generated assembly:

| Register | Purpose |
| :--- | :--- |
| `$t0`–`$t9` | Caller-save temporary and working registers |
| `$a0`–`$a3` | First four function arguments; remaining arguments use the stack |
| `$v0` | Function return value and syscall/service selection |
| `$sp` | Stack pointer; points to the lowest occupied or reserved stack address |
| `$fp` | Frame pointer; points to the current call frame base |
| `$ra` | Return address for `jal` |

The compiler must not emit references to other registers. Integers, booleans,
floats, pointers, and object references are all represented as 32-bit words.
Booleans use `0` for false and `1` for true.

### Register use conventions

- `$t0`–`$t9` are scratch registers and are not preserved across calls.
- `$a0`–`$a3` contain arguments 1–4. The callee may overwrite them.
- `$v0` contains a function's return value when control returns to the caller.
- `$sp` is adjusted only at function prologue, epilogue, or call setup.
- `$fp` remains fixed for the duration of a call frame.
- `$ra` is saved in the frame by a non-leaf function.

## 2. Instruction mnemonics

Labels use an identifier followed by `:`. Comments begin with `#`.
The three-operand arithmetic instructions use `destination, source1, source2`
while pseudo-instructions use the forms shown below.

### Data movement

| Mnemonic | Syntax | Semantics |
| :--- | :--- | :--- |
| `li` | `li $d, immediate` | Load a 32-bit integer or boolean literal into `$d`. |
| `la` | `la $d, label` | Load the address of a data label into `$d`. |
| `move` | `move $d, $s` | Copy `$s` into `$d`. |
| `lw` | `lw $d, offset($b)` | Load a word from memory at `$b + offset`. |
| `sw` | `sw $s, offset($b)` | Store `$s` at memory at `$b + offset`. |

Loads and stores may also use a global data label directly, such as
`lw $t0, count` and `sw $t0, count`.
Top-level TAC assignments of integer or boolean constants to variables are
emitted as initialized `.word` entries in `.data`.

### Integer arithmetic

| Mnemonic | Syntax | Semantics |
| :--- | :--- | :--- |
| `add` | `add $d, $s1, $s2` | Signed integer addition: `$d = $s1 + $s2`. |
| `sub` | `sub $d, $s1, $s2` | Integer subtraction: `$d = $s1 - $s2`. |
| `mul` | `mul $d, $s1, $s2` | Integer multiplication: `$d = $s1 * $s2`. |
| `div` | `div $d, $s1, $s2` | Signed integer division; truncates toward zero. |
| `rem` | `rem $d, $s1, $s2` | Signed remainder: `$d = $s1 - ($s1 / $s2) * $s2`. |
| `neg` | `neg $d, $s` | Two's-complement negation: `$d = -$s`. |

Division and remainder by zero are runtime errors. Generated code must not
silently replace them with an arbitrary value.

### Comparisons and logical operations

| Mnemonic | Syntax | Semantics |
| :--- | :--- | :--- |
| `slt` | `slt $d, $s1, $s2` | `$d = 1` if `$s1 < $s2`, otherwise `0`. |
| `sle` | `sle $d, $s1, $s2` | `$d = 1` if `$s1 <= $s2`, otherwise `0`. |
| `sgt` | `sgt $d, $s1, $s2` | `$d = 1` if `$s1 > $s2`, otherwise `0`. |
| `sge` | `sge $d, $s1, $s2` | `$d = 1` if `$s1 >= $s2`, otherwise `0`. |
| `seq` | `seq $d, $s1, $s2` | `$d = 1` if `$s1 == $s2`, otherwise `0`. |
| `sne` | `sne $d, $s1, $s2` | `$d = 1` if `$s1 != $s2`, otherwise `0`. |
| `and` | `and $d, $s1, $s2` | Bitwise AND. |
| `or` | `or $d, $s1, $s2` | Bitwise OR. |
| `not` | `not $d, $s` | Logical NOT of a boolean word: `1` if `$s == 0`, else `0`. |

For boolean `AND` and `OR`, operands and destinations contain only `0` or `1`.
Control-flow `ifTrue` and `ifFalse` test that word as a boolean.

### Control flow

| Mnemonic | Syntax | Semantics |
| :--- | :--- | :--- |
| `b` | `b label` | Unconditional branch to `label`. |
| `beq` | `beq $s1, $s2, label` | Branch if `$s1 == $s2`. |
| `bne` | `bne $s1, $s2, label` | Branch if `$s1 != $s2`. |
| `beqz` | `beqz $s, label` | Branch if `$s == 0`. |
| `bnez` | `bnez $s, label` | Branch if `$s != 0`. |
| `jal` | `jal label` | Save `$ra` and jump to `label`. |
| `jalr` | `jalr $s` | Save the return address in `$ra` and jump to the address in `$s`. Used for virtual method calls. |
| `jr` | `jr $s` | Jump to the address in `$s`. |
| `nop` | `nop` | No operation. |
| `syscall` | `syscall` | Invoke the runtime service selected by `$v0`. |

Functions are entered through `jal functionLabel`. The callee's epilogue
returns with `jr $ra`.

## 3. Data and section directives

The assembler accepts the following section directives:

| Directive | Syntax | Purpose |
| :--- | :--- | :--- |
| `.data` | `.data` | Begin the read/write data section. |
| `.text` | `.text` | Begin the code section. |
| `.word` | `name: .word value, ...` | Emit one or more 32-bit data words. |
| `.asciiz` | `name: .asciiz "text"` | Emit a UTF-8 string followed by a zero byte. |
| `.space` | `name: .space bytes` | Reserve zero-filled bytes (used for the heap). |

`.word` operands may also be data or code labels, such as `class_Dog: .word class_Animal, 8, Dog__sound`.

Example:

```asm
.data
message: .asciiz "Hello"
zeroes:  .word 0, 0, 0

.text
main:
    la $a0, message
    li $v0, 4
    syscall
    li $v0, 10
    syscall
```

All data declarations use the form `label: directive operands`.
The generated program must place its entry point at a label named `main`.

## 4. System calls

The target reserves `$v0` for the requested service and `$a0`–`$a3` for service
parameters. The `syscall` mnemonic is emitted only for runtime services.

| `$v0` | Service | Input | Result |
| ---: | :--- | :--- | :--- |
| `1` | Print integer | `$a0` = integer | None |
| `4` | Print string | `$a0` = address | None |
| `5` | Read integer | None | Integer in `$v0` |
| `10` | Exit | None | Terminates execution |

## 5. Stack frame layout

The stack grows toward lower addresses. Every stack slot is 4 bytes and every
frame is 4-byte aligned. `$sp` points to the lowest address allocated by the
current frame. `$fp` is the stable base for frame-relative loads and stores.

A non-leaf call frame is laid out as follows:

```text
   Higher addresses
+--------------------------+
| caller stack frame       |
+--------------------------+
| incoming arg 5+          |  `$fp - 4` onwards
+--------------------------+
| return address (`$ra`)   |  `$fp + 0`
+--------------------------+
| saved frame pointer      |  `$fp + 4`
+--------------------------+
| saved callee registers   |  `$fp + 8` onwards
+--------------------------+
| local variables          |
+--------------------------+
| outgoing argument slots  |
+--------------------------+
| lowest reserved frame    |  `$sp`
+--------------------------+
   Lower addresses
```

The exact offsets are assigned by the code generator, but the convention is:

- The incoming first four arguments are in `$a0`–`$a3`.
- Incoming argument five and above arrive below or above `$fp` according to the
  caller's outgoing-slot layout.
- The callee saves `$ra` at `$fp + 0` and the caller's frame pointer at
  `$fp + 4`.
- Local scalar values use positive offsets from `$fp`, starting after the saved
  register area.
- `$sp` is decremented to reserve all local and outgoing storage before use.
- Temporary/scratch register values do not need to be preserved across calls.

### Prologue

A function with a frame of `frameSize` bytes, including all aligned local and
outgoing storage, uses this pattern:

```asm
functionLabel:
    move $t9, $fp
    add $sp, $sp, -frameSize
    move $fp, $sp
    sw $ra, 0($fp)
    sw $t9, 4($fp)
```

The store of `$fp` at `$fp + 4` is a snapshot of the caller's frame pointer:
the callee must copy the caller's old `$fp` into a temporary before executing
`move $fp, $sp`, or save it before moving `$sp` in the first place.
The generated prologue must follow that order exactly.

The concrete offsets are implementation details of the code generator. Frame
metadata must be consistent within a function and must preserve the alignment
and saved-register locations.

### Epilogue

Before returning, the callee restores `$fp` and `$ra`, releases the frame, and
returns:

```asm
    lw $ra, 0($fp)
    lw $fp, 4($fp)
    add $sp, $sp, frameSize
    jr $ra
```

For a function that returns a value, that value must be in `$v0` before control
passes to the epilogue. A `void` function leaves `$v0` unchanged.

### Calls

The caller evaluates arguments in source order and places arguments 1–4 in
`$a0`–`$a3`. Arguments after the fourth are placed in outgoing argument slots
at `$sp` before `jal`. The caller must set up and release these slots around
the call.

No caller-save registers are preserved by the callee. The caller must copy any
live temporary value into a memory slot or reload it after `jal`.

## 6. Memory and addressing

Assembly operands use labels or frame-relative address expressions:

```asm
lw $t0, -8($fp)
sw $t0, -8($fp)
lw $t1, 0($t0)
sw $t1, 0($t0)
```

Array and object base addresses are values in registers. Element offsets are
calculated by the code generator in bytes and then used by `lw` or `sw`.
Generated memory accesses must be aligned to 4-byte boundaries.

## 7. Object model and heap

### Object layout

Every slot is 4 bytes. An object is a heap block with a one-word header:

```text
block + 0 : class descriptor pointer   (object header)
block + 4 : field 0                    <- an object reference points here
block + 8 : field 1
...
```

An object reference points at the first field, so field offsets are
0, 4, 8, ... and the descriptor is read with `-4(obj)`.
Inherited fields come first and keep the parent's offsets. A subclass object can
therefore be used wherever its parent class is expected.

### Class descriptor (vtable)

One descriptor per class is emitted in `.data`:

```asm
class_Animal: .word 0, 4, Animal__sound, Animal__describe
class_Dog:    .word class_Animal, 8, Dog__sound, Animal__describe, Dog__score
```

| Offset | Content |
| :--- | :--- |
| `+0` | Parent descriptor address, or `0` |
| `+4` | Instance size in bytes (fields only) |
| `+8 + 4*k` | Address of the method in slot `k` |

A subclass keeps the slot numbers of its parent. An overridden method replaces
the entry in its slot, and an inherited method points at the parent's code.
Constructors are not virtual.

### Heap and allocation

`heap_ptr` holds the next free address inside the zero-filled `heap_start` region:

```asm
heap_ptr:   .word heap_start
heap_start: .space 65536
```

`t = new Dog` (field size 8) is translated to:

```asm
    lw $t0, heap_ptr            # block address
    li $t1, 12                  # 8 bytes of fields + 4 byte header
    add $t1, $t0, $t1
    sw $t1, heap_ptr            # advance the heap pointer
    la $t1, class_Dog
    sw $t1, 0($t0)              # header = class descriptor
    li $t1, 4
    add $t0, $t0, $t1           # object reference -> first field
    li $t1, 4
    sw $t1, 0($t0)              # default value of inherited field legs
    li $t1, 3
    sw $t1, 4($t0)              # default value of tricks
    sw $t0, <slot of t>
```

Field defaults are the class-level initializers (`int legs = 4;`). Fields
without an initializer are set to `0`.

### Field access

`result = *(obj + offset)` becomes `lw $v, offset($obj)` and
`*(obj + offset) = value` becomes `sw $v, offset($obj)`.
Inside a method, a bare field name is the same access through the implicit
`self` parameter, which is passed in `$a0` (declared parameters start at `$a1`).

### Virtual method calls

`obj.method(args)` passes `obj` in `$a0` and dispatches through the descriptor:

```asm
    lw $t0, -4($a0)             # receiver's class descriptor
    lw $t0, 8($t0)              # method slot k at 8 + 4*k
    jalr $t0
```

The class stored in the object, not the declared type of the variable,
selects the method, so overrides are honoured. Plain functions and
constructors are still called with `jal label`.