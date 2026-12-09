'use strict';
// Corner Shop order rules: pure functions over a plain state object, so shop.js and the tests share them.
// State: { products: [{id, name, priceCents, stock}], orders: [{id, productId, quantity, totalCents, status, createdAt, expiresAt}] }

const crypto = require('node:crypto');

const EXPIRY_MS = 10_000;
const STATUSES = ['awaiting_payment', 'paid', 'declined', 'expired', 'cancelled'];

function seed() {
  return {
    products: [
      { id: 'coffee', name: 'Coffee', priceCents: 413, stock: 10 },
      { id: 'tea', name: 'Tea', priceCents: 317, stock: 10 },
      { id: 'cocoa', name: 'Cocoa', priceCents: 219, stock: 10 },
    ],
    orders: [],
  };
}

function findOrder(state, orderId) {
  return state.orders.find((order) => order.id === String(orderId));
}

function returnStock(state, order) {
  const product = state.products.find((p) => p.id === order.productId);
  if (product) product.stock += order.quantity;
}

// Holds the stock and records the order as awaiting payment. Returns {order} or {error, code}.
function placeOrder(state, productId, quantity, now) {
  const product = state.products.find((p) => p.id === String(productId));
  if (!product) return { error: 'unknown product', code: 404 };
  if (!Number.isInteger(quantity) || quantity < 1) return { error: 'quantity must be a whole number of at least 1', code: 400 };
  if (product.stock < quantity) return { error: `only ${product.stock} ${product.name} left`, code: 409 };
  product.stock -= quantity;
  const order = {
    id: `ord-${crypto.randomBytes(5).toString('hex')}`,
    productId: product.id,
    quantity,
    totalCents: product.priceCents * quantity,
    status: 'awaiting_payment',
    createdAt: now,
    expiresAt: now + EXPIRY_MS,
  };
  state.orders.push(order);
  return { order };
}

// A payment outcome changes only an order that is still awaiting payment. Returns {changed, order, reason}.
function applyOutcome(state, orderId, outcome) {
  const order = findOrder(state, orderId);
  if (!order) return { changed: false, reason: 'unknown order' };
  if (outcome !== 'approved' && outcome !== 'declined') return { changed: false, order, reason: `unknown outcome ${outcome}` };
  if (order.status !== 'awaiting_payment') return { changed: false, order, reason: `order already ${order.status}` };
  if (outcome === 'approved') {
    order.status = 'paid';
  } else {
    order.status = 'declined';
    returnStock(state, order);
  }
  return { changed: true, order };
}

// Only an order awaiting payment can be cancelled. Returns {changed, order, reason}.
function cancelOrder(state, orderId) {
  const order = findOrder(state, orderId);
  if (!order) return { changed: false, reason: 'unknown order' };
  if (order.status !== 'awaiting_payment') return { changed: false, order, reason: `order already ${order.status}` };
  order.status = 'cancelled';
  returnStock(state, order);
  return { changed: true, order };
}

// Expires every order still awaiting payment whose deadline has passed; returns the orders it expired.
function expireDue(state, now) {
  const expired = [];
  for (const order of state.orders) {
    if (order.status === 'awaiting_payment' && now >= order.expiresAt) {
      order.status = 'expired';
      returnStock(state, order);
      expired.push(order);
    }
  }
  return expired;
}

function publicState(state) {
  return {
    products: state.products.map(({ id, name, priceCents, stock }) => ({ id, name, priceCents, stock })),
    orders: state.orders.map(publicOrder),
  };
}

function publicOrder({ id, productId, quantity, totalCents, status }) {
  return { id, productId, quantity, totalCents, status };
}

module.exports = { EXPIRY_MS, STATUSES, seed, findOrder, placeOrder, applyOutcome, cancelOrder, expireDue, publicState, publicOrder };
