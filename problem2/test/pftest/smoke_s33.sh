#!/bin/bash
# S33: FDP core_demand_only. Defaults must not change behaviour. runs inside container, cwd /submission/problem1
T=../problem2/test/pftest; H=../problem2/test/iqtest/se_iq.py; O=../problem2/test/pftest/out_s33
NEW=third_party/gem5-pfdev/build/X86/gem5.opt; OLD=third_party/gem5-755342f55449/build/X86/gem5.opt
run(){ n=$1; b=$2; j=$3; mkdir -p $O/$n; $b -d $O/$n $H $T/stream 8 "$j" > $O/$n/run.log 2>&1; echo "exit=$?" >> $O/$n/run.log; }
I=interval_evictions=512
run old_fdp  $OLD "{\"p2L2Pf\": \"fdp:$I\"}" &
run new_fdp  $NEW "{\"p2L2Pf\": \"fdp:$I\"}" &
run old_stock $OLD '{}' &
run new_stock $NEW '{}' &
run new_core $NEW "{\"p2L2Pf\": \"fdp:$I,core_demand_only=True\"}" &
wait
for d in $O/*/; do n=$(basename $d); printf '%-10s %s %s\n' $n "$(grep -E '^exit=' $d/run.log)" "$(grep -E '^simTicks' $d/stats.txt)"; done
X='^host|fbSkipped'
for c in fdp stock; do echo "diff $c (excluding host* and new stats): $(diff <(grep -vE "$X" $O/old_$c/stats.txt) <(grep -vE "$X" $O/new_$c/stats.txt) | wc -l)"; done
grep -E 'fdp\.(pollutionMisses|pollExact|fbSkipped)' $O/new_fdp/stats.txt | awk '{print $1, $2}'
grep -E "fdp\.(fbSkipped|late|demandMisses|intervals) " $O/new_core/stats.txt $O/new_fdp/stats.txt | awk '{print $1, $2}'
