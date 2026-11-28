# Specification

## R-1
`clamp(value, min, max)` in `src/clamp.js` returns `min` when `value < min`, exact `max` when `value > max`, `value` otherwise, and throws `RangeError` for non-finite arguments or `min > max`.

## R-2
Preserve existing `src/` modules and keep `node --test` passing.
