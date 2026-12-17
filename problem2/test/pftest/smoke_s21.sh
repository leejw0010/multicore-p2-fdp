#!/bin/bash
# runs inside container, cwd /submission/problem1
T=../problem2/test/pftest; H=../problem2/test/iqtest/se_iq.py; O=../problem2/test/pftest/out_s21
NEW=third_party/gem5-pfdev/build/X86/gem5.opt; OLD=third_party/gem5-d162fe87f934/build/X86/gem5.opt
run(){ n=$1; b=$2; j=$3; mkdir -p $O/$n; $b -d $O/$n $H $T/stream 8 "$j" > $O/$n/run.log 2>&1; echo "exit=$?" >> $O/$n/run.log; }
I=interval_evictions=512
run old_srch  $OLD "{\"p2L2Pf\": \"fdp:controller=search,$I\"}" &
run new_srch  $NEW "{\"p2L2Pf\": \"fdp:controller=search,$I\"}" &
run old_stock $OLD '{}' &
run new_stock $NEW '{}' &
run bandit    $NEW "{\"p2L2Pf\": \"fdp:controller=bandit,$I\"}" &
run bandit_c1 $NEW "{\"p2L2Pf\": \"fdp:controller=bandit,bandit_c=0.1,$I\"}" &
run jit_s1    $NEW '{"p2MemJitterPs": 2000, "p2MemJitterSeed": 1}' &
run jit_s2    $NEW '{"p2MemJitterPs": 2000, "p2MemJitterSeed": 2}' &
wait
for d in $O/*/; do n=$(basename $d); printf '%-10s %s %s\n' $n "$(grep -E '^exit=' $d/run.log)" "$(grep -E '^simTicks' $d/run.log)"; done
