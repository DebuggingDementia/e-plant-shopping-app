import { createSlice } from '@reduxjs/toolkit';
const cartSlice = createSlice({
  name: 'cart', initialState: { items: [], status: 'loading' },
  reducers: {
    replaceItems(state, action) { state.items = action.payload; },
    setCartStatus(state, action) { state.status = action.payload; },
    addItem(state, action) {
      const product = action.payload;
      const amount = Number.isInteger(product.quantity) && product.quantity > 0 ? product.quantity : 1;
      const existing = state.items.find((item) => item.id === product.id);
      if (existing) existing.quantity += amount;
      else state.items.push({ ...product, quantity: amount });
    },
    removeItem(state, action) { state.items = state.items.filter((item) => item.id !== action.payload); },
    updateQuantity(state, action) {
      const { id, quantity } = action.payload;
      const item = state.items.find((entry) => entry.id === id);
      if (!item) return;
      if (quantity <= 0) state.items = state.items.filter((entry) => entry.id !== id);
      else item.quantity = Math.floor(quantity);
    },
  },
});
export const { addItem, removeItem, replaceItems, setCartStatus, updateQuantity } = cartSlice.actions;
export const selectCartItems = (state) => state.cart.items;
export const selectCartQuantity = (state) => state.cart.items.reduce((sum, item) => sum + item.quantity, 0);
export const selectCartTotal = (state) => state.cart.items.reduce((sum, item) => sum + Number(item.price) * item.quantity, 0);
export const selectCartStatus = (state) => state.cart.status;
export default cartSlice.reducer;
