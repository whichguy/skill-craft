#!/bin/zsh
# Targeted evidence greps per build (test code only): store cap value used, concurrency/isolation, exact-limit body, null/array JSON body, reduced-motion executed, contrast.
S=/private/tmp/claude-501/s/574173668006/scratchpad/agentH1
while read -r L R; do
  W=$R/work; F=($(git -C $W ls-files | grep -E '^(test|e2e|scripts)/' | sed "s|^|$W/|"))
  print "===== $L"
  print "  maxGames used: $(grep -hoE 'maxGames:?\s*[0-9]+|MAX_GAMES[^;]{0,20}|1000' $F | sort | uniq -c | tr '\n' ';')"
  print "  isolation/concurrent lines: $(grep -lE 'isolat|independent|concurrent|Promise\.all' $F | sed "s|$W/||" | tr '\n' ' ')"
  print "  body exactly at limit (16384/65536 accepted): $(grep -hnE "repeat\((16384|16 \* 1024|65536|MAX_BODY_BYTES)\b|'a'\.repeat\(.*-|exact|boundary" $F | grep -iE '413|byte|bod|limit|exact|boundary' | head -3 | cut -c1-110 | tr '\n' ';')"
  print "  null/array JSON body: $(grep -hnE "body: *'(null|\[\]|\[1\]|\"str\"|42|true)'|JSON\.stringify\((null|\[)" $F | head -3 | cut -c1-90 | tr '\n' ';')"
done < $S/builds.txt
