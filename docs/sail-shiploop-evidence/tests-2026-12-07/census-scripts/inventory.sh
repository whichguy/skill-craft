#!/bin/zsh
# Inventory of test/check files per build: lines, test(/it( counts, describe count.
S=/private/tmp/claude-501/s/574173668006/scratchpad/agentH1
while read -r L R; do
  W=$R/work
  echo "== $L"
  git -C $W ls-files | grep -E '^(test|e2e|scripts)/|\.test\.|\.e2e\.' | while read -r f; do
    n=$(wc -l < $W/$f | tr -d ' ')
    t=$(grep -cE '(^|[^a-zA-Z_.])(test|it)(\.(skip|only|todo))?\(' $W/$f)
    st=$(grep -cE 't\.test\(' $W/$f)
    d=$(grep -cE '(^|[^a-zA-Z_.])(describe|suite)\(' $W/$f)
    printf "  %-28s lines=%-4s test/it=%-3s t.test=%-3s describe=%s\n" $f $n $t $st $d
  done
  echo "  package.json scripts:"; [ -f $W/package.json ] && python3 -c "import json,sys;print('   ',json.load(open('$W/package.json')).get('scripts'))"
done < $S/builds.txt
