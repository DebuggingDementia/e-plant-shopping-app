import { useCallback, useEffect, useState } from 'react';
import { CommerceContext } from './commerce';
import { useDispatch, useSelector } from 'react-redux';
import { addItem, removeItem, replaceItems, selectCartItems, setCartStatus, updateQuantity } from './CartSlice';
import { api } from './api';
import { track, resetTrackingQueue } from './tracking';

const GUEST_KEY = 'paradise-nursery-guest-cart';
const IMPORT_KEY = 'paradise-nursery-guest-import-key';
const asCartItems = (cart) => cart.items.map(({ product, quantity }) => ({ ...product, quantity }));
const readGuest = () => { try { return JSON.parse(localStorage.getItem(GUEST_KEY) || '[]'); } catch { return []; } };

export function CommerceProvider({ children }) {
  const dispatch = useDispatch();
  const items = useSelector(selectCartItems);
  const [user, setUser] = useState(null);
  const [ready, setReady] = useState(false);
  const [products, setProducts] = useState([]);
  const [categories, setCategories] = useState([]);
  const [categorySlugs, setCategorySlugs] = useState({});
  const [catalogError, setCatalogError] = useState('');
  const [cartError, setCartError] = useState('');
  const [mergeReport, setMergeReport] = useState(null);

  const refreshCatalog = useCallback(async () => {
    try {
      const [listing, groups] = await Promise.all([api('products/?page_size=48'), api('categories/')]);
      setProducts(listing.results); setCategories(groups.map((item) => item.name)); setCategorySlugs(Object.fromEntries(groups.map((item) => [item.name, item.slug]))); setCatalogError('');
    } catch (error) { setCatalogError(error.message); }
  }, []);

  const loadCart = useCallback(async () => {
    dispatch(setCartStatus('loading'));
    try {
      const cart = await api('cart/');
      dispatch(replaceItems(asCartItems(cart)));
      dispatch(setCartStatus('ready'));
      setCartError('');
    } catch (error) { dispatch(setCartStatus('error')); setCartError(error.message); }
  }, [dispatch]);

  const mergeGuest = useCallback(async (guest) => {
    if (!guest.length) { await loadCart(); return; }
    let importKey = localStorage.getItem(IMPORT_KEY);
    if (!importKey) { importKey = crypto.randomUUID(); localStorage.setItem(IMPORT_KEY, importKey); }
    dispatch(setCartStatus('loading'));
    try {
      const result = await api('cart/merge/', { method: 'POST', body: { import_key: importKey, items: guest.map(({ id, quantity }) => ({ id, quantity })) } });
      dispatch(replaceItems(asCartItems(result.cart)));
      dispatch(setCartStatus('ready'));
      setMergeReport(result.merge);
      setCartError('');
      localStorage.removeItem(GUEST_KEY);
      localStorage.removeItem(IMPORT_KEY);
    } catch (error) { dispatch(setCartStatus('error')); setCartError(`Guest cart could not be merged: ${error.message}`); }
  }, [dispatch, loadCart]);
  const retryCart = useCallback(async () => {
    if (!user) {
      try {
        const session = await api('auth/session/');
        setUser(session.user);
        if (session.user) await mergeGuest(readGuest());
        else { dispatch(replaceItems(readGuest())); dispatch(setCartStatus('ready')); setCartError(''); }
      } catch (error) { setCartError(error.message); }
      return;
    }
    const guest = readGuest();
    if (guest.length) await mergeGuest(guest);
    else await loadCart();
  }, [user, dispatch, mergeGuest, loadCart]);

  useEffect(() => {
    let active = true;
    const start = async () => {
      await refreshCatalog();
      try {
        const session = await api('auth/session/');
        if (!active) return;
        setUser(session.user);
        if (session.user) await mergeGuest(readGuest());
        else { dispatch(replaceItems(readGuest())); dispatch(setCartStatus('ready')); }
      } catch (error) {
        if (active) { setCartError(error.message); dispatch(setCartStatus('error')); }
      } finally { if (active) setReady(true); }
    };
    start();
    return () => { active = false; };
  }, [dispatch, mergeGuest, refreshCatalog]);

  useEffect(() => { if (ready && !user) localStorage.setItem(GUEST_KEY, JSON.stringify(items)); }, [items, ready, user]);

  const signIn = async (path, values) => {
    resetTrackingQueue();
    const data = await api(`auth/${path}/`, { method: 'POST', body: values });
    setUser(data.user);
    await mergeGuest(readGuest());
    return data;
  };
  const signOut = async () => {
    await api('auth/logout/', { method: 'POST' });
    resetTrackingQueue();
    setUser(null); setMergeReport(null); setCartError('');
    dispatch(replaceItems([])); dispatch(setCartStatus('ready'));
    localStorage.removeItem(GUEST_KEY); localStorage.removeItem(IMPORT_KEY);
  };
  const addToCart = async (product, quantity = 1) => {
    if (!user) { dispatch(addItem({ ...product, quantity })); track('add_to_cart', { product_id: product.id }); return; }
    try { const cart = await api('cart/', { method: 'POST', body: { product_id: product.id, quantity } }); dispatch(replaceItems(asCartItems(cart))); setCartError(''); track('add_to_cart', { product_id: product.id }); }
    catch (error) { setCartError(error.message); throw error; }
  };
  const changeQuantity = async (item, quantity) => {
    if (!user) { dispatch(updateQuantity({ id: item.id, quantity })); if (quantity <= 0) track('remove_from_cart', { product_id: item.id }); return; }
    try { const cart = quantity <= 0 ? await api(`cart/items/${item.id}/`, { method: 'DELETE' }) : await api(`cart/items/${item.id}/`, { method: 'PATCH', body: { quantity } }); dispatch(replaceItems(asCartItems(cart))); setCartError(''); if (quantity <= 0) track('remove_from_cart', { product_id: item.id }); }
    catch (error) { setCartError(error.message); throw error; }
  };
  const removeFromCart = async (item) => {
    if (!user) { dispatch(removeItem(item.id)); track('remove_from_cart', { product_id: item.id }); return; }
    await changeQuantity(item, 0);
  };
  const refreshSession = async () => { const session = await api('auth/session/'); setUser(session.user); return session.user; };
  const refreshAfterCheckout = async () => { await loadCart(); await refreshCatalog(); };
  return <CommerceContext.Provider value={{ user, ready, products, categories, categorySlugs, catalogError, cartError, mergeReport,
    refreshCatalog, loadCart, retryCart, signIn, signOut, addToCart, changeQuantity, removeFromCart, refreshSession, refreshAfterCheckout, setCartError }}>{children}</CommerceContext.Provider>;
}
