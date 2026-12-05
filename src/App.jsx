import { useEffect, useState } from 'react';
import { useSelector } from 'react-redux';
import { selectCartQuantity } from './CartSlice';
import CartItem from './CartItem';
import CatalogPage from './CatalogPage';
import HomePage from './HomePage';
import { BagIcon } from './Icons';
import ProductDetail from './ProductDetail';
import './App.css';

const base = import.meta.env.BASE_URL;
const isPlainClick = (event) => event.button === 0 && !event.metaKey && !event.ctrlKey && !event.shiftKey && !event.altKey;

function App() {
  const [routeKey, setRouteKey] = useState(() => window.location.search);
  const [cartOpen, setCartOpen] = useState(false);
  const [selectedProduct, setSelectedProduct] = useState(null);
  const cartQuantity = useSelector(selectCartQuantity);
  const catalogView = new URLSearchParams(routeKey).get('view') === 'catalog';

  useEffect(() => {
    const onPopState = () => setRouteKey(window.location.search);
    window.addEventListener('popstate', onPopState);
    return () => window.removeEventListener('popstate', onPopState);
  }, []);

  useEffect(() => {
    document.title = catalogView ? 'Plant catalog — Paradise Nursery' : 'Paradise Nursery — A little green. A different feeling.';
  }, [catalogView]);

  const navigate = (event, destination) => {
    if (!isPlainClick(event)) return;
    event.preventDefault();
    window.history.pushState({}, '', destination);
    setRouteKey(window.location.search);
    if (destination.includes('#')) {
      requestAnimationFrame(() => document.getElementById(destination.split('#')[1])?.scrollIntoView({ behavior: 'instant' }));
    } else {
      window.scrollTo({ top: 0, behavior: 'instant' });
    }
  };

  const navigateCatalog = (event, category) => {
    const params = new URLSearchParams({ view: 'catalog' });
    if (category) params.set('category', category);
    navigate(event, `${base}?${params}`);
  };
  const navigateHome = (event, anchor = '') => navigate(event, `${base}${anchor}`);

  return <>
    <a className="skip-link" href="#main">Skip to content</a>
    <header className="site-header">
      <a className="brand" href={`${base}#top`} onClick={(event) => navigateHome(event, '#top')} aria-label="Paradise Nursery, home"><span className="brand__mark" aria-hidden="true">✳</span><span>Paradise <em>Nursery</em></span></a>
      <nav className="main-nav" aria-label="Main navigation">
        <a href={`${base}#story`} onClick={(event) => navigateHome(event, '#story')}>Our spaces</a>
        <a href={`${base}#collections`} onClick={(event) => navigateHome(event, '#collections')}>Collections</a>
        <a href={catalogView ? '#main' : `${base}?view=catalog`} onClick={catalogView ? undefined : (event) => navigateCatalog(event)} aria-current={catalogView ? 'page' : undefined}>Shop plants</a>
      </nav>
      <a className="mobile-shop-link" href={catalogView ? `${base}#top` : `${base}?view=catalog`} onClick={(event) => catalogView ? navigateHome(event, '#top') : navigateCatalog(event)}>{catalogView ? 'Home' : 'Shop'}</a>
      <button className="cart-trigger" type="button" onClick={() => setCartOpen(true)} aria-label={`Open cart, ${cartQuantity} ${cartQuantity === 1 ? 'item' : 'items'}`}><BagIcon /><span className="cart-trigger__text">Cart</span><span className="cart-trigger__count">{cartQuantity}</span></button>
    </header>
    {catalogView ? <CatalogPage key={routeKey} onOpenDetails={setSelectedProduct} /> : <HomePage onNavigateCatalog={navigateCatalog} onOpenDetails={setSelectedProduct} />}
    <footer className="site-footer page-gutter"><a className="brand" href={`${base}#top`} onClick={(event) => navigateHome(event, '#top')}><span className="brand__mark" aria-hidden="true">✳</span><span>Paradise <em>Nursery</em></span></a><p>A little green. A different feeling.</p><a href="#main">Back to top ↑</a></footer>
    <CartItem open={cartOpen} onClose={() => setCartOpen(false)} />
    {selectedProduct && <ProductDetail product={selectedProduct} onClose={() => setSelectedProduct(null)} />}
  </>;
}

export default App;
