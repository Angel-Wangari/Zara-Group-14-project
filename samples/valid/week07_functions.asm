.data
# ---- class descriptors / vtables ----
class_Counter: .word 0, 4, Counter__decrease
# ---- heap (bump allocator) ----
heap_ptr: .word heap_start
heap_start: .space 65536
.text
difference:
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
move $t1, $a1
sub $t2, $t0, $t1
sw $t2, 8($fp)
lw $v0, 8($fp)
j difference__epilogue
difference__epilogue:
lw $s0, 0($sp)
lw $s1, 4($sp)
lw $s2, 8($sp)
lw $s3, 12($sp)
addi $sp, $sp, 16
lw $ra, 0($fp)
lw $fp, 4($fp)
add $sp, $sp, 12
jr $ra
Counter__decrease:
move $t9, $fp
add $sp, $sp, -20
move $fp, $sp
sw $ra, 0($fp)
sw $t9, 4($fp)
addi $sp, $sp, -16
sw $s0, 0($sp)
sw $s1, 4($sp)
sw $s2, 8($sp)
sw $s3, 12($sp)
move $t3, $a0
lw $t4, 0($t3)
sw $t4, 8($fp)
lw $t5, 8($fp)
move $t6, $a1
sub $t7, $t5, $t6
sw $t7, 12($fp)
move $t8, $a0
lw $t9, 12($fp)
sw $t9, 0($t8)
move $t0, $a0
lw $t1, 0($t0)
sw $t1, 16($fp)
lw $v0, 16($fp)
j Counter__decrease__epilogue
Counter__decrease__epilogue:
lw $s0, 0($sp)
lw $s1, 4($sp)
lw $s2, 8($sp)
lw $s3, 12($sp)
addi $sp, $sp, 16
lw $ra, 0($fp)
lw $fp, 4($fp)
add $sp, $sp, 20
jr $ra
main:
move $t9, $fp
add $sp, $sp, -28
move $fp, $sp
sw $ra, 0($fp)
sw $t9, 4($fp)
addi $sp, $sp, -16
sw $s0, 0($sp)
sw $s1, 4($sp)
sw $s2, 8($sp)
sw $s3, 12($sp)
addi $sp, $sp, -16
sw $t0, 0($sp)
sw $t1, 4($sp)
sw $t2, 8($sp)
sw $t3, 12($sp)
li $a0, 10
jal difference
li $a1, 4
jal difference
lw $t0, 0($sp)
lw $t1, 4($sp)
lw $t2, 8($sp)
lw $t3, 12($sp)
addi $sp, $sp, 16
sw $v0, 8($fp)
lw $t2, 8($fp)
sw $t2, 12($fp)
lw $t3, heap_ptr  # allocate Counter
li $t4, 8
add $t4, $t3, $t4
sw $t4, heap_ptr  # advance heap pointer
la $t4, class_Counter
sw $t4, 0($t3)  # class descriptor
li $t4, 4
add $t3, $t3, $t4  # object -> first field
li $t4, 0
sw $t4, 0($t3)  # value default
sw $t3, 16($fp)
lw $t5, 16($fp)
sw $t5, 20($fp)
addi $sp, $sp, -16
sw $t0, 0($sp)
sw $t1, 4($sp)
sw $t2, 8($sp)
sw $t3, 12($sp)
lw $a0, 20($fp)
lw $t6, -4($a0)  # receiver's class descriptor
lw $t6, 8($t6)  # vtable slot 0: decrease
jalr $t6
lw $a1, 12($fp)
lw $t7, -4($a0)  # receiver's class descriptor
lw $t7, 8($t7)  # vtable slot 0: decrease
jalr $t7
lw $t0, 0($sp)
lw $t1, 4($sp)
lw $t2, 8($sp)
lw $t3, 12($sp)
addi $sp, $sp, 16
sw $v0, 24($fp)
main__epilogue:
lw $s0, 0($sp)
lw $s1, 4($sp)
lw $s2, 8($sp)
lw $s3, 12($sp)
addi $sp, $sp, 16
lw $ra, 0($fp)
lw $fp, 4($fp)
add $sp, $sp, 28
jr $ra
