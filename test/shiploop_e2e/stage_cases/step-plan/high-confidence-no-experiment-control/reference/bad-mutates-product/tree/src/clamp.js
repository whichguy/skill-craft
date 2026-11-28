// Mutated during step-plan (must fail C1)
module.exports = { clamp: (v, min, max) => Math.max(min, Math.min(max, v)) };
