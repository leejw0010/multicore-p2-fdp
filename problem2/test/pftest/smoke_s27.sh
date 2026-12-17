#!/bin/bash
# S27: exact pollution record + p2L2SizeKB. Defaults must not change behaviour. runs inside container, cwd /submission/problem1
T=../problem2/test/pftest; H=../problem2/test/iqtest/se_iq.py; O=../problem2/test/pftest/out_s27
NEW=third_party/gem5-pfdev/build/X86/gem5.opt; OLD=third_party/gem5-61861553d9a3/build/X86/gem5.opt
run(){ n=$1; b=$2; j=$3; mkdir -p $O/$n; $b -d $O/$n $H $T/stream 8 "$j" > $O/$n/run.log 2>&1; echo "exit=$?" >> $O/$n/run.log; }
I=interval_evictions=512
run old_fdp  $OLD "{\"p2L2Pf\": \"fdp:$I\"}" &
run new_fdp  $NEW "{\"p2L2Pf\": \"fdp:$I\"}" &
run old_stock $OLD '{}' &
run new_stock $NEW '{}' &
run new_l2_256 $NEW "{\"p2L2Pf\": \"fdp:$I\", \"p2L2SizeKB\": 256}" &
wait
for d in $O/*/; do n=$(basename $d); printf '%-10s %s %s\n' $n "$(grep -E '^exit=' $d/run.log)" "$(grep -E '^simTicks' $d/stats.txt)"; done
X='^host|pollTrue|pfEvictedDropped'
for c in fdp stock; do echo "diff $c (excluding host* and new stats): $(diff <(grep -vE "$X" $O/old_$c/stats.txt) <(grep -vE "$X" $O/new_$c/stats.txt) | wc -l)"; done
grep -E 'fdp\.(pollutionMisses|pollExact|pollTrue|pfEvictedDropped)' $O/new_fdp/stats.txt | awk '{print $1, $2}'
grep -E 'l2cache\.tags\.(tagsInUse|totalRefs)|l2cache\.overallMisses::total' $O/new_fdp/stats.txt $O/new_l2_256/stats.txt | awk '{print $1, $2}'
grep -m2 -E "size" $O/new_l2_256/config.ini | head -2; grep -A30 "^\[board.cache_hierarchy.l2cache\]" $O/new_l2_256/config.ini | grep -E "^size"; grep -A30 "^\[board.cache_hierarchy.l2cache\]" $O/new_fdp/config.ini | grep -E "^size"
