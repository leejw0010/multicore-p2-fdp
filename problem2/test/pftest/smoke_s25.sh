#!/bin/bash
# S25 (analysis C): pollution attribution stats must not change behaviour. runs inside container, cwd /submission/problem1
T=../problem2/test/pftest; H=../problem2/test/iqtest/se_iq.py; O=../problem2/test/pftest/out_s25
NEW=third_party/gem5-pfdev/build/X86/gem5.opt; OLD=third_party/gem5-e9494c0227d9/build/X86/gem5.opt
run(){ n=$1; b=$2; j=$3; mkdir -p $O/$n; $b -d $O/$n $H $T/stream 8 "$j" > $O/$n/run.log 2>&1; echo "exit=$?" >> $O/$n/run.log; }
I=interval_evictions=512
run old_fdp  $OLD "{\"p2L2Pf\": \"fdp:$I\"}" &
run new_fdp  $NEW "{\"p2L2Pf\": \"fdp:$I\"}" &
run old_srch $OLD "{\"p2L2Pf\": \"fdp:controller=search,$I\"}" &
run new_srch $NEW "{\"p2L2Pf\": \"fdp:controller=search,$I\"}" &
wait
for d in $O/*/; do n=$(basename $d); printf '%-10s %s %s\n' $n "$(grep -E '^exit=' $d/run.log)" "$(grep -E '^simTicks' $d/stats.txt)"; done
for c in fdp srch; do echo "diff $c (excluding host* and new poll* stats):"; diff <(grep -vE '^host|pollTrigger|pollExact|pollVictim' $O/old_$c/stats.txt) <(grep -vE '^host|pollTrigger|pollExact|pollVictim' $O/new_$c/stats.txt) | wc -l; done
grep -E 'pollutionMisses|filterSets|pollTrigger|pollExact|pollVictim' $O/new_fdp/stats.txt
