#!/bin/bash
# S35: P2PfLRU prefetch-aware L2 insertion. Defaults/obs must not change behaviour. inside container, cwd /submission/problem1
T=../problem2/test/pftest; H=../problem2/test/iqtest/se_iq.py; O=../problem2/test/pftest/out_s35
NEW=third_party/gem5-pfdev/build/X86/gem5.opt; OLD=third_party/gem5-00cc9250a914/build/X86/gem5.opt
run(){ n=$1; b=$2; j=$3; mkdir -p $O/$n; $b -d $O/$n $H $T/stream 8 "$j" > $O/$n/run.log 2>&1; echo "exit=$?" >> $O/$n/run.log; }
P='"p2L2Pf": "fdp:feedback=False,level=3"'
run old_stock $OLD '{}' &
run new_stock $NEW '{}' &
run old_st3 $OLD "{$P}" &
run new_st3 $NEW "{$P}" &
run new_obs $NEW "{$P, \"p2L2Insert\": \"obs\"}" &
run new_pf  $NEW "{$P, \"p2L2Insert\": \"pf\"}" &
run new_up  $NEW "{$P, \"p2L2Insert\": \"up\"}" &
run new_pfup $NEW "{$P, \"p2L2Insert\": \"pf+up\"}" &
wait
for d in $O/*/; do n=$(basename $d); printf '%-10s %s %s\n' $n "$(grep -E '^exit=' $d/run.log)" "$(grep -E '^simTicks' $d/stats.txt)"; done
X='^host|replacement_policy\.(demandFills|ownPfFills|upPfFills|mergedPfFills|demotedFills)'
echo "diff stock old/new: $(diff <(grep -vE "$X" $O/old_stock/stats.txt) <(grep -vE "$X" $O/new_stock/stats.txt) | wc -l)"
echo "diff st3 old/new: $(diff <(grep -vE "$X" $O/old_st3/stats.txt) <(grep -vE "$X" $O/new_st3/stats.txt) | wc -l)"
echo "diff st3 new/obs: $(diff <(grep -vE "$X" $O/new_st3/stats.txt) <(grep -vE "$X" $O/new_obs/stats.txt) | wc -l)"
for n in new_obs new_pf new_up new_pfup; do echo "== $n"; grep -E "l2cache\.replacement_policy\.|l2cache\.demandMisses::total|l2cache\.prefetcher\.pfUseful |l2cache\.HardPFReq\.mshrMisses::total" $O/$n/stats.txt | awk '{print $1, $2}'; done
