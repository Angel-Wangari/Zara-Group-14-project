calculate:
move $t9, $fp
add $sp, $sp, -32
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
lw $t3, 8($fp)
sw $t3, 12($fp)
move $t4, $a0
move $t5, $a1
mul $t6, $t4, $t5
sw $t6, 16($fp)
lw $t7, 16($fp)
sw $t7, 20($fp)
lw $t8, 12($fp)
lw $t9, 20($fp)
sub $t0, $t8, $t9
sw $t0, 24($fp)
lw $t1, 24($fp)
sw $t1, 28($fp)
lw $v0, 28($fp)
j calculate__epilogue
calculate__epilogue:
lw $s0, 0($sp)
lw $s1, 4($sp)
lw $s2, 8($sp)
lw $s3, 12($sp)
addi $sp, $sp, 16
lw $ra, 0($fp)
lw $fp, 4($fp)
add $sp, $sp, 32
jr $ra
main:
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
addi $sp, $sp, -16
sw $t0, 0($sp)
sw $t1, 4($sp)
sw $t2, 8($sp)
sw $t3, 12($sp)
li $a0, 12
jal calculate
li $a1, 3
jal calculate
lw $t0, 0($sp)
lw $t1, 4($sp)
lw $t2, 8($sp)
lw $t3, 12($sp)
addi $sp, $sp, 16
sw $v0, 8($fp)
main__epilogue:
lw $s0, 0($sp)
lw $s1, 4($sp)
lw $s2, 8($sp)
lw $s3, 12($sp)
addi $sp, $sp, 16
lw $ra, 0($fp)
lw $fp, 4($fp)
add $sp, $sp, 12
jr $ra
