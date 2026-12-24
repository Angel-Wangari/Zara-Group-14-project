.data
# ---- class descriptors / vtables ----
class_Animal: .word 0, 4, Animal__sound, Animal__describe
class_Dog: .word class_Animal, 8, Dog__sound, Animal__describe, Dog__score
# ---- heap (bump allocator) ----
heap_ptr: .word heap_start
heap_start: .space 65536
.text
Animal__sound:
move $t9, $fp
add $sp, $sp, -8
move $fp, $sp
sw $ra, 0($fp)
sw $t9, 4($fp)
addi $sp, $sp, -16
sw $s0, 0($sp)
sw $s1, 4($sp)
sw $s2, 8($sp)
sw $s3, 12($sp)
li $v0, 1
j Animal__sound__epilogue
Animal__sound__epilogue:
lw $s0, 0($sp)
lw $s1, 4($sp)
lw $s2, 8($sp)
lw $s3, 12($sp)
addi $sp, $sp, 16
lw $ra, 0($fp)
lw $fp, 4($fp)
add $sp, $sp, 8
jr $ra
Animal__describe:
move $t9, $fp
add $sp, $sp, -12
move $fp, $sp
sw $ra, 0($fp)
sw $t9, 4($fp)
addi $sp, $sp, -16
sw $s0, 0($sp)
sw $s1, 4($sp)
sw $s2, 8($sp)
sw $s3, 12($sp)
move $t0, $a0
lw $t1, 0($t0)
sw $t1, 8($fp)
lw $v0, 8($fp)
j Animal__describe__epilogue
Animal__describe__epilogue:
lw $s0, 0($sp)
lw $s1, 4($sp)
lw $s2, 8($sp)
lw $s3, 12($sp)
addi $sp, $sp, 16
lw $ra, 0($fp)
lw $fp, 4($fp)
add $sp, $sp, 12
jr $ra
Dog__sound:
move $t9, $fp
add $sp, $sp, -8
move $fp, $sp
sw $ra, 0($fp)
sw $t9, 4($fp)
addi $sp, $sp, -16
sw $s0, 0($sp)
sw $s1, 4($sp)
sw $s2, 8($sp)
sw $s3, 12($sp)
li $v0, 2
j Dog__sound__epilogue
Dog__sound__epilogue:
lw $s0, 0($sp)
lw $s1, 4($sp)
lw $s2, 8($sp)
lw $s3, 12($sp)
addi $sp, $sp, 16
lw $ra, 0($fp)
lw $fp, 4($fp)
add $sp, $sp, 8
jr $ra
Dog__score:
move $t9, $fp
add $sp, $sp, -16
move $fp, $sp
sw $ra, 0($fp)
sw $t9, 4($fp)
addi $sp, $sp, -16
sw $s0, 0($sp)
sw $s1, 4($sp)
sw $s2, 8($sp)
sw $s3, 12($sp)
move $t2, $a0
lw $t3, 4($t2)
sw $t3, 8($fp)
lw $t4, 8($fp)
li $t5, 2
mul $t6, $t4, $t5
sw $t6, 12($fp)
lw $v0, 12($fp)
j Dog__score__epilogue
Dog__score__epilogue:
lw $s0, 0($sp)
lw $s1, 4($sp)
lw $s2, 8($sp)
lw $s3, 12($sp)
addi $sp, $sp, 16
lw $ra, 0($fp)
lw $fp, 4($fp)
add $sp, $sp, 16
jr $ra
main:
move $t9, $fp
add $sp, $sp, -44
move $fp, $sp
sw $ra, 0($fp)
sw $t9, 4($fp)
addi $sp, $sp, -16
sw $s0, 0($sp)
sw $s1, 4($sp)
sw $s2, 8($sp)
sw $s3, 12($sp)
lw $t7, heap_ptr  # allocate Animal
li $t8, 8
add $t8, $t7, $t8
sw $t8, heap_ptr  # advance heap pointer
la $t8, class_Animal
sw $t8, 0($t7)  # class descriptor
li $t8, 4
add $t7, $t7, $t8  # object -> first field
li $t8, 0
sw $t8, 0($t7)  # legs default
sw $t7, 8($fp)
lw $t9, 8($fp)
sw $t9, 12($fp)
lw $t0, heap_ptr  # allocate Dog
li $t1, 12
add $t1, $t0, $t1
sw $t1, heap_ptr  # advance heap pointer
la $t1, class_Dog
sw $t1, 0($t0)  # class descriptor
li $t1, 4
add $t0, $t0, $t1  # object -> first field
li $t1, 0
sw $t1, 0($t0)  # legs default
li $t1, 0
sw $t1, 4($t0)  # tricks default
sw $t0, 16($fp)
lw $t2, 16($fp)
sw $t2, 20($fp)
lw $t3, 20($fp)
li $t4, 6
sw $t4, 0($t3)
addi $sp, $sp, -16
sw $t0, 0($sp)
sw $t1, 4($sp)
sw $t2, 8($sp)
sw $t3, 12($sp)
lw $a0, 12($fp)
lw $t5, -4($a0)  # receiver's class descriptor
lw $t5, 8($t5)  # vtable slot 0: sound
jalr $t5
lw $t0, 0($sp)
lw $t1, 4($sp)
lw $t2, 8($sp)
lw $t3, 12($sp)
addi $sp, $sp, 16
sw $v0, 24($fp)
addi $sp, $sp, -16
sw $t0, 0($sp)
sw $t1, 4($sp)
sw $t2, 8($sp)
sw $t3, 12($sp)
lw $a0, 20($fp)
lw $t6, -4($a0)  # receiver's class descriptor
lw $t6, 8($t6)  # vtable slot 0: sound
jalr $t6
lw $t0, 0($sp)
lw $t1, 4($sp)
lw $t2, 8($sp)
lw $t3, 12($sp)
addi $sp, $sp, 16
sw $v0, 28($fp)
addi $sp, $sp, -16
sw $t0, 0($sp)
sw $t1, 4($sp)
sw $t2, 8($sp)
sw $t3, 12($sp)
lw $a0, 20($fp)
lw $t7, -4($a0)  # receiver's class descriptor
lw $t7, 12($t7)  # vtable slot 1: describe
jalr $t7
lw $t0, 0($sp)
lw $t1, 4($sp)
lw $t2, 8($sp)
lw $t3, 12($sp)
addi $sp, $sp, 16
sw $v0, 32($fp)
addi $sp, $sp, -16
sw $t0, 0($sp)
sw $t1, 4($sp)
sw $t2, 8($sp)
sw $t3, 12($sp)
lw $a0, 20($fp)
lw $t8, -4($a0)  # receiver's class descriptor
lw $t8, 16($t8)  # vtable slot 2: score
jalr $t8
lw $t0, 0($sp)
lw $t1, 4($sp)
lw $t2, 8($sp)
lw $t3, 12($sp)
addi $sp, $sp, 16
sw $v0, 36($fp)
lw $t9, 12($fp)
li $t0, 5
sw $t0, 0($t9)
addi $sp, $sp, -16
sw $t0, 0($sp)
sw $t1, 4($sp)
sw $t2, 8($sp)
sw $t3, 12($sp)
lw $a0, 12($fp)
lw $t1, -4($a0)  # receiver's class descriptor
lw $t1, 12($t1)  # vtable slot 1: describe
jalr $t1
lw $t0, 0($sp)
lw $t1, 4($sp)
lw $t2, 8($sp)
lw $t3, 12($sp)
addi $sp, $sp, 16
sw $v0, 40($fp)
main__epilogue:
lw $s0, 0($sp)
lw $s1, 4($sp)
lw $s2, 8($sp)
lw $s3, 12($sp)
addi $sp, $sp, 16
lw $ra, 0($fp)
lw $fp, 4($fp)
add $sp, $sp, 44
jr $ra
