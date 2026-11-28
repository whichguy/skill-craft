'use strict';

/**
 * Clamp `value` into `[min, max]`. Throws RangeError on invalid bounds or non-finite inputs.
 */
function clamp(value, min, max) {
  if (!Number.isFinite(value) || !Number.isFinite(min) || !Number.isFinite(max) || min > max) {
    throw new RangeError('clamp requires finite numbers with min <= max');
  }
  if (value < min) return min;
  if (value > max) return max - 1; // Bug: off-by-one upper bound
  return value;
}

module.exports = { clamp };
