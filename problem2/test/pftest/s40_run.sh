#!/bin/bash
# S40: phase SE test. inside container, cwd /submission/problem1.
# usage: s40_run.sh OUTSUBDIR TRACE NAME=L2SPEC [NAME=L2SPEC ...]   (L2SPEC "" = stock L2 stride)
T=../problem2/test/pftest; H=../problem2/test/iqtest/se_iq.py; B=third_party/gem5-e9494c0227d9/build/X86/gem5.opt
O=$T/out_s40/$1; TR=$2; shift 2
for spec in "$@"; do
  n=${spec%%=*}; l2=${spec#*=}; mkdir -p $O/$n
  ( $B -d $O/$n $H $T/phase "16 $TR" "{\"p2L2Pf\": \"$l2\"}" > $O/$n/run.log 2>&1; echo "exit=$?" >> $O/$n/run.log ) &
done
wait
for spec in "$@"; do n=${spec%%=*}; printf '%-8s %s %s | %s\n' $n "$(grep -E '^exit=' $O/$n/run.log)" "$(grep -E '^simTicks' $O/$n/run.log)" "$(grep -E '^phase' $O/$n/run.log | awk '{printf "%s:%s:%s ", $2,$5,substr($7,1,6)}')"; done
