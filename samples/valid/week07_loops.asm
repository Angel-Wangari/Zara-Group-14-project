sum_to_zero:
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
li $t0, 0
sw $t0, 8($fp)
move $t1, $a0
sw $t1, 12($fp)
tac_L0:
lw $t2, 12($fp)
li $t3, 0
sgt $t4, $t2, $t3
sw $t4, 16($fp)
lw $t5, 16($fp)
beqz $t5, tac_L1
lw $t6, 8($fp)
lw $t7, 12($fp)
sub $t8, $t6, $t7
sw $t8, 20($fp)
lw $t9, 20($fp)
sw $t9, 8($fp)
lw $t0, 12($fp)
li $t1, 1
sub $t2, $t0, $t1
sw $t2, 24($fp)
lw $t3, 24($fp)
sw $t3, 12($fp)
b tac_L0
tac_L1:
move $t4, $a0
sw $t4, 28($fp)
tac_L2:
lw $t5, 8($fp)
lw $t6, 28($fp)
sub $t7, $t5, $t6
sw $t7, 32($fp)
lw $t8, 32($fp)
sw $t8, 8($fp)
lw $t9, 28($fp)
li $t0, 1
sub $t1, $t9, $t0
sw $t1, 36($fp)
lw $t2, 36($fp)
sw $t2, 28($fp)
lw $t3, 28($fp)
li $t4, 0
sgt $t5, $t3, $t4
sw $t5, 40($fp)
lw $t6, 40($fp)
bnez $t6, tac_L2
lw $v0, 8($fp)
j sum_to_zero__epilogue
sum_to_zero__epilogue:
lw $s0, 0($sp)
lw $s1, 4($sp)
lw $s2, 8($sp)
lw $s3, 12($sp)
addi $sp, $sp, 16
lw $ra, 0($fp)
lw $fp, 4($fp)
add $sp, $sp, 44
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
li $a0, 5
jal sum_to_zero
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
