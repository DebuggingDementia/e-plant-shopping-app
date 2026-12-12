import { useEffect, useState } from 'react';
import { useSelector } from 'react-redux';
import { selectCartQuantity } from './CartSlice';
import { useCommerce } from './commerce';
import AccountPage from './AccountPage';
import CartItem from './CartItem';
import CatalogPage from './CatalogPage';
import CheckoutPage from './CheckoutPage';
import HomePage from './HomePage';
import { BagIcon } from './Icons';
import ProductDetail from './ProductDetail';
import AnalyticsConsent from './AnalyticsConsent';
import { initializeTracking, track } from './tracking';
import './App.css';

const base = import.meta.env.BASE_URL;
const isPlainClick = (event) => !event || (event.button === 0 && !event.metaKey && !event.ctrlKey && !event.shiftKey && !event.altKey);
function App() {
  const [routeKey, setRouteKey] = useState(() => window.location.search);
  const [cartOpen, setCartOpen] = useState(false);
  const [selectedProduct, setSelectedProduct] = useState(null);
  const cartQuantity = useSelector(selectCartQuantity);
  const { products, categories, categorySlugs, catalogError, refreshCatalog, ready } = useCommerce();
  const params = new URLSearchParams(routeKey);
  const view = params.get('view') || 'home';
  useEffect(() => { const onPop = () => setRouteKey(window.location.search); window.addEventListener('popstate', onPop); return () => window.removeEventListener('popstate', onPop); }, []);
  useEffect(() => { if (ready) initializeTracking().catch(() => {}); }, [ready]);
  useEffect(() => { if (ready && view !== 'dashboard') { track('page_view', { route: view }); if (view === 'checkout') track('checkout_started', { route: 'checkout' }); } }, [view, ready]);
  useEffect(() => { document.title = `${view === 'home' ? 'A little green. A different feeling.' : view === 'catalog' ? 'Plant catalog' : view === 'checkout' ? 'Checkout' : 'Your account'} — Paradise Nursery`; }, [view]);
  const navigate = (destination, event) => {
    if (!isPlainClick(event)) return;
    event?.preventDefault();
    window.history.pushState({}, '', destination);
    setRouteKey(window.location.search);
    setCartOpen(false);
    if (destination.includes('#')) requestAnimationFrame(() => document.getElementById(destination.split('#')[1])?.scrollIntoView({ behavior: 'instant' }));
    else window.scrollTo({ top: 0, behavior: 'instant' });
  };
  const navigateCatalog = (event, category) => { const query = new URLSearchParams({ view: 'catalog' }); if (category) query.set('category', category); navigate(`${base}?${query}`, event); };
  const navigateHome = (event, anchor = '') => navigate(`${base}${anchor}`, event);
  const navigateAccount = (section = 'overview', event, orderId) => { const query = new URLSearchParams({ view: 'account', section }); if (orderId) query.set('order', orderId); navigate(`${base}?${query}`, event); };
  const navigateCheckout = () => navigate(`${base}?view=checkout`);
  const openDetails = (product) => { setSelectedProduct(product); track('product_view', { route: 'product', product_id: product.id }); };
  const openOrder = (orderId) => navigate(`${base}?view=account&section=orders&order=${orderId}&placed=1`);
  return <>
    <a className="skip-link" href="#main">Skip to content</a>
    <header className="site-header">
      <a className="brand" href={`${base}#top`} onClick={(event) => navigateHome(event, '#top')} aria-label="Paradise Nursery, home"><span className="brand__mark" aria-hidden="true">✳</span><span>Paradise <em>Nursery</em></span></a>
      <nav className="main-nav" aria-label="Main navigation"><a href={`${base}#story`} onClick={(event) => navigateHome(event, '#story')}>Find a spot</a><a href={`${base}#collections`} onClick={(event) => navigateHome(event, '#collections')}>Collections</a><a href={`${base}?view=catalog`} onClick={(event) => navigateCatalog(event)} aria-current={view === 'catalog' ? 'page' : undefined}>Shop plants</a><a href={`${base}?view=account`} onClick={(event) => navigateAccount('overview', event)} aria-current={view === 'account' ? 'page' : undefined}>Account</a></nav>
      <a className="mobile-shop-link" href={`${base}?view=catalog`} onClick={(event) => navigateCatalog(event)}>Shop</a><a className="mobile-account-link" href={`${base}?view=account`} onClick={(event) => navigateAccount('overview', event)} aria-label="Your account">Account</a>
      <button className="cart-trigger" type="button" onClick={() => setCartOpen(true)} aria-label={`Open cart, ${cartQuantity} ${cartQuantity === 1 ? 'item' : 'items'}`}><BagIcon /><span className="cart-trigger__text">Cart</span><span className="cart-trigger__count">{cartQuantity}</span></button>
    </header>
    {catalogError && <div className="catalog-load-error page-gutter" role="alert">Catalog could not be loaded: {catalogError} <button type="button" onClick={refreshCatalog}>Retry</button></div>}
    {view === 'catalog' ? <CatalogPage key="catalog" products={products} categories={categories} categorySlugs={categorySlugs} onOpenDetails={openDetails} /> : view === 'account' ? <AccountPage key={`${params.get('section') || params.get('action') || 'overview'}-${params.get('order') || ''}`} section={params.get('section') || params.get('action') || 'overview'} token={params.get('token')} orderId={params.get('order')} placed={params.get('placed') === '1'} onNavigate={navigateAccount} onShop={() => navigateCatalog()} /> : view === 'checkout' ? <CheckoutPage onNavigateAccount={() => navigateAccount('login')} onOrder={openOrder} /> : <HomePage products={products} categories={categories} categorySlugs={categorySlugs} onNavigateCatalog={navigateCatalog} onOpenDetails={openDetails} />}
    <footer className="site-footer page-gutter"><a className="brand" href={`${base}#top`} onClick={(event) => navigateHome(event, '#top')}><span className="brand__mark" aria-hidden="true">✳</span><span>Paradise <em>Nursery</em></span></a><p>A little green. A different feeling.</p><AnalyticsConsent /><a href="#main">Back to top ↑</a></footer>
    <CartItem open={cartOpen} onClose={() => setCartOpen(false)} onCheckout={navigateCheckout} />
    {selectedProduct && <ProductDetail product={selectedProduct} onClose={() => setSelectedProduct(null)} />}
  </>;
}
export default App;
