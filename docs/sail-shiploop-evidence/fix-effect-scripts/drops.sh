#!/bin/zsh
# print context drops > 50% between consecutive usage events: line, prev, cur
f=$1
jq -c 'select(.type=="usage") | [input_line_number, (.usage.input_tokens + (.usage.cache_read_input_tokens//0))]' $f | awk -F'[][,]' '{n=$2; t=$3; if (p>0 && t < p*0.5) print "drop at events line " n ": " p " -> " t; p=t}'
