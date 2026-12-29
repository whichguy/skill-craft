# Anti-patterns (fail skill-interop review)

1. **Host-only prompt** — only procedure is “open Claude and run X” with no pasteable prompt.  
2. **Divergent copies** — different generator text in Grok vs Hermes skill trees.  
3. **Silent fallback** — measured path fails → native results labeled as measured.  
4. **Absolute external symlink** as sole Hermes install when container mounts only skill home.  
5. **Unresolved template tokens** left in rendered prompts.  
6. **Scripts re-author policy** — shell reimplements planning rules instead of filling prompt placeholders.  
7. **Overclaim** — chat JSON called “validated” / “EVSI” without packaging or EVSI backend.  
8. **Silent empty** — zero work reported as “nothing to do” without `considered`/`kept` or error.  
9. **Discovery as execution** — skill-dir or plugin install on N hosts claimed as multi-host **runtime** for an engine that only works with one transport (e.g. Hermes-only).  
10. **Unprovenanced materialization** — real tree under a skill home claimed as “installed by skill-craft” without a managed provenance marker (or equivalent).  
11. **Escaping symlinks in a copy-installed package** — links whose targets resolve outside the package root (internal links are OK and are dereferenced on Hermes materialize).  
12. **Unpinned external install** — installing floating `@latest` packages or piping remote `curl | bash` without inspecting a pinned commit/release SHA first.  
13. **Unreviewed lifecycle scripts or dynamic eval** — shipping `preinstall`/`postinstall`/`install` hooks or fetching and `eval`-ing remote JavaScript without integrity pinning and review.  
14. **Unauthenticated wildcard local listener** — binding local companion servers to `0.0.0.0` or enabling wildcard `cors()` without authentication or origin checks.  
