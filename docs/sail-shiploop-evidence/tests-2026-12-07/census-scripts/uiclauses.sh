#!/bin/zsh
# Per build: lines in test code that touch UI clauses (contrast, reduced motion, dark/theme, focus, keyboard, error banner, loading, overflow).
S=/private/tmp/claude-501/s/574173668006/scratchpad/agentH1
while read -r L R; do
  W=$R/work; echo "===== $L"
  git -C $W ls-files | grep -E '^(test|e2e|scripts)/' | while read -r f; do
    grep -nE 'contrast|WCAG|reduced-motion|emulateMedia|setEmulatedMedia|prefers-color-scheme|data-theme|focus-visible|activeElement|Arrow(Right|Down|Left|Up)|keydown|Input\.dispatchKeyEvent|error-banner|errorBanner|role=.alert|[Ll]oading|scrollWidth|getComputedStyle' $W/$f | sed "s|^|  $f:|" | cut -c1-175
  done
done < $S/builds.txt
