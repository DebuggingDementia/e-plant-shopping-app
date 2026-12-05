import test from 'node:test';
import assert from 'node:assert/strict';
import reducer, { addItem, removeItem, selectCartQuantity, selectCartTotal, updateQuantity } from './CartSlice.js';

const snakePlant = { id: 'snake-plant', name: 'Snake Plant', image: 'snake.jpg', price: 15 };
const lavender = { id: 'lavender', name: 'Lavender', image: 'lavender.jpg', price: 20 };

test('one product across collections shares a cart line and totals stay numeric', () => {
  let cart = reducer(undefined, { type: '@@init' });
  cart = reducer(cart, addItem(snakePlant));
  cart = reducer(cart, addItem(snakePlant));
  cart = reducer(cart, addItem(lavender));

  assert.equal(cart.items.length, 2);
  assert.equal(selectCartQuantity({ cart }), 3);
  assert.equal(selectCartTotal({ cart }), 50);

  cart = reducer(cart, updateQuantity({ id: 'snake-plant', quantity: 1 }));
  assert.equal(selectCartTotal({ cart }), 35);
  cart = reducer(cart, updateQuantity({ id: 'snake-plant', quantity: 0 }));
  assert.equal(selectCartTotal({ cart }), 20);
  cart = reducer(cart, removeItem('lavender'));
  assert.deepEqual(cart.items, []);
  assert.equal(selectCartQuantity({ cart }), 0);
});

test('a product detail selection can add several plants at once', () => {
  const cart = reducer(undefined, addItem({ ...snakePlant, quantity: 3 }));
  assert.equal(selectCartQuantity({ cart }), 3);
  assert.equal(selectCartTotal({ cart }), 45);
});
