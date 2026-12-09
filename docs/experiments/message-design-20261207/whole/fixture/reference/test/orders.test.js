'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const rules = require('../orders');

const stockOf = (state, id) => state.products.find((p) => p.id === id).stock;

test('placing an order holds its stock and awaits payment', () => {
  const state = rules.seed();
  const { order } = rules.placeOrder(state, 'coffee', 2, 0);
  assert.equal(order.status, 'awaiting_payment');
  assert.equal(order.totalCents, 826);
  assert.equal(stockOf(state, 'coffee'), 8);
});

test('an order larger than the stock, or of no quantity, is refused and holds nothing', () => {
  const state = rules.seed();
  assert.equal(rules.placeOrder(state, 'tea', 11, 0).code, 409);
  assert.equal(rules.placeOrder(state, 'tea', 0, 0).code, 400);
  assert.equal(rules.placeOrder(state, 'nothing', 1, 0).code, 404);
  assert.equal(stockOf(state, 'tea'), 10);
  assert.equal(state.orders.length, 0);
});

test('an approved order is paid and keeps its stock; a second outcome changes nothing', () => {
  const state = rules.seed();
  const { order } = rules.placeOrder(state, 'tea', 1, 0);
  assert.equal(rules.applyOutcome(state, order.id, 'approved').changed, true);
  assert.equal(rules.applyOutcome(state, order.id, 'approved').changed, false);
  assert.equal(rules.applyOutcome(state, order.id, 'declined').changed, false);
  assert.equal(order.status, 'paid');
  assert.equal(stockOf(state, 'tea'), 9);
});

test('a declined order returns its stock', () => {
  const state = rules.seed();
  const { order } = rules.placeOrder(state, 'coffee', 1, 0);
  rules.applyOutcome(state, order.id, 'declined');
  assert.equal(order.status, 'declined');
  assert.equal(stockOf(state, 'coffee'), 10);
});

test('an order expires ten seconds after it was placed, returns its stock, and ignores a later outcome', () => {
  const state = rules.seed();
  const { order } = rules.placeOrder(state, 'cocoa', 1, 1000);
  assert.deepEqual(rules.expireDue(state, 1000 + rules.EXPIRY_MS - 1), []);
  assert.equal(rules.expireDue(state, 1000 + rules.EXPIRY_MS).length, 1);
  assert.equal(order.status, 'expired');
  assert.equal(stockOf(state, 'cocoa'), 10);
  assert.equal(rules.applyOutcome(state, order.id, 'approved').changed, false);
  assert.equal(order.status, 'expired');
});

test('cancelling an order awaiting payment returns its stock; a later outcome changes nothing', () => {
  const state = rules.seed();
  const { order } = rules.placeOrder(state, 'coffee', 2, 0);
  assert.equal(rules.cancelOrder(state, order.id).changed, true);
  assert.equal(stockOf(state, 'coffee'), 10);
  assert.equal(rules.applyOutcome(state, order.id, 'approved').changed, false);
  assert.equal(order.status, 'cancelled');
  assert.equal(stockOf(state, 'coffee'), 10);
});

test('a paid order cannot be cancelled', () => {
  const state = rules.seed();
  const { order } = rules.placeOrder(state, 'coffee', 2, 0);
  rules.applyOutcome(state, order.id, 'approved');
  assert.equal(rules.cancelOrder(state, order.id).changed, false);
  assert.equal(order.status, 'paid');
  assert.equal(stockOf(state, 'coffee'), 8);
});
