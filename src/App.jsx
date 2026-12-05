import { useEffect, useState } from 'react';
import { useDispatch, useSelector } from 'react-redux';
import { addItem, selectCartItems, selectCartQuantity } from './CartSlice';
import CartItem from './CartItem';
import { categories, featuredProducts, formatPrice, products } from './catalog';
import './App.css';

const image = (name) => `${import.meta.env.BASE_URL}images/editorial/${name}.jpg`;

function ArrowIcon() {
  return <svg aria-hidden="true" viewBox="0 0 24 24" fill="none"><path d="M4 12h15m-6-6 6 6-6 6" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" /></svg>;
}

function BagIcon() {
  return <svg aria-hidden="true" viewBox="0 0 24 24" fill="none"><path d="M4 8h16l-1 12H5L4 8Z M9 9V6a3 3 0 0 1 6 0v3" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" /></svg>;
}

function ProductCard({ product, featured = false, category = 'All plants' }) {
  const dispatch = useDispatch();
  const quantity = useSelector((state) => selectCartItems(state).find((item) => item.id === product.id)?.quantity ?? 0);
  const shownCategory = category === 'All plants' ? product.categories[0] : category;

  return (
    <article className={`plant-card ${featured ? 'plant-card--featured' : ''}`}>
      <div className="plant-card__image-wrap">
        <img src={product.image} alt={`${product.name} plant`} loading="lazy" decoding="async" width="600" height="690" />
        {quantity > 0 && <span className="plant-card__in-cart">{quantity} in cart</span>}
      </div>
      <div className="plant-card__details">
        <div>
          <p className="eyebrow plant-card__category">{shownCategory}</p>
          <h3>{product.name}</h3>
        </div>
        <p className="plant-card__price">{formatPrice(product.price)}</p>
      </div>
      <button className="plant-card__action" type="button" onClick={() => dispatch(addItem(product))} aria-label={`${quantity ? 'Add another' : 'Add'} ${product.name} to cart`}>
        <span>{quantity ? 'Add another' : 'Add to cart'}</span><ArrowIcon />
      </button>
    </article>
  );
}

function App() {
  const [category, setCategory] = useState('All plants');
  const [cartOpen, setCartOpen] = useState(false);
  const cartQuantity = useSelector(selectCartQuantity);
  const visibleProducts = category === 'All plants' ? products : products.filter((product) => product.categories.includes(category));

  useEffect(() => {
    const targets = document.querySelectorAll('[data-reveal]');
    if (!('IntersectionObserver' in window)) {
      targets.forEach((target) => target.classList.add('is-visible'));
      return;
    }
    const observer = new IntersectionObserver((entries) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting) {
          entry.target.classList.add('is-visible');
          observer.unobserve(entry.target);
        }
      });
    }, { threshold: 0.08 });
    targets.forEach((target) => observer.observe(target));
    return () => observer.disconnect();
  }, []);

  return (
    <>
      <a className="skip-link" href="#main">Skip to content</a>
      <header className="site-header">
        <a className="brand" href="#top" aria-label="Paradise Nursery, back to top">
          <span className="brand__mark" aria-hidden="true">✳</span>
          <span>Paradise <em>Nursery</em></span>
        </a>
        <nav className="main-nav" aria-label="Main navigation">
          <a href="#story">Our spaces</a>
          <a href="#collections">Collections</a>
          <a href="#catalog">Shop plants</a>
        </nav>
        <a className="mobile-shop-link" href="#catalog">Shop</a>
        <button className="cart-trigger" type="button" onClick={() => setCartOpen(true)} aria-label={`Open cart, ${cartQuantity} ${cartQuantity === 1 ? 'item' : 'items'}`}>
          <BagIcon /><span className="cart-trigger__text">Cart</span><span className="cart-trigger__count">{cartQuantity}</span>
        </button>
      </header>

      <main id="main">
        <section className="hero" id="top" aria-labelledby="hero-title">
          <img className="hero__image" src={image('hero-room')} alt="A leafy plant beside a chair in a sunlit living room" loading="eager" width="1800" height="1013" />
          <div className="hero__shade" />
          <div className="hero__content page-gutter">
            <p className="eyebrow hero__eyebrow">Paradise Nursery / Spaces to settle into</p>
            <h1 id="hero-title">A little green.<br /><em>A different feeling.</em></h1>
            <p className="hero__copy">The room you know, with something new to notice. Find a plant that feels at home with you.</p>
            <a className="button button--light" href="#collections">Find your plant <ArrowIcon /></a>
          </div>
          <div className="hero__foot page-gutter"><span>01 / A place to begin</span><a href="#story">Scroll to explore <span aria-hidden="true">↓</span></a></div>
        </section>

        <section className="story section-pad page-gutter" id="story" aria-labelledby="story-title">
          <div className="section-heading story__heading reveal" data-reveal>
            <p className="eyebrow">01 / Possibility</p>
            <h2 id="story-title">Make room for<br /><em>something living.</em></h2>
            <p>It starts in the places you already use. A desk, a sunny shelf, a corner that could be yours again.</p>
          </div>
          <div className="scene-grid">
            <figure className="scene scene--desk reveal" data-reveal><div className="scene__image"><img src={image('desk')} alt="A leafy plant on a wooden desk beside a notebook" loading="lazy" decoding="async" width="768" height="1152" /></div><figcaption><span>01</span><strong>The desk</strong><span>A pause between the pages.</span></figcaption></figure>
            <figure className="scene scene--shelf reveal" data-reveal><div className="scene__image"><img src={image('shelf')} alt="Small potted plants on a sunny wooden shelf" loading="lazy" decoding="async" width="768" height="1152" /></div><figcaption><span>02</span><strong>The sunny shelf</strong><span>Something to catch the light.</span></figcaption></figure>
            <figure className="scene scene--corner reveal" data-reveal><div className="scene__image"><img src={image('corner')} alt="A potted plant in a quiet reading corner" loading="lazy" decoding="async" width="768" height="1152" /></div><figcaption><span>03</span><strong>The quiet corner</strong><span>A reason to stay a little longer.</span></figcaption></figure>
          </div>
        </section>

        <section className="collections section-pad" id="collections" aria-labelledby="collections-title">
          <div className="collections__inner page-gutter">
            <div className="section-heading collections__heading reveal" data-reveal>
              <p className="eyebrow">02 / Discovery</p>
              <h2 id="collections-title">Start with what<br /><em>draws you in.</em></h2>
              <p>Browse the familiar, the fragrant, and the easy to live with. Each collection is a way into the same nursery.</p>
              <a className="text-link" href="#catalog" onClick={() => setCategory('All plants')}>See all 26 plants <ArrowIcon /></a>
            </div>
            <div className="collection-list" aria-label="Plant collections">
              {categories.map((item, index) => (
                <a href="#catalog" className="collection-link" key={item} onClick={() => setCategory(item)}>
                  <span className="collection-link__number">0{index + 1}</span><span>{item}</span><span className="collection-link__count">06 plants</span><ArrowIcon />
                </a>
              ))}
            </div>
          </div>
        </section>

        <section className="featured section-pad page-gutter" aria-labelledby="featured-title">
          <div className="section-heading featured__heading reveal" data-reveal>
            <div><p className="eyebrow">03 / Choosing</p><h2 id="featured-title">A few to <em>begin with.</em></h2></div>
            <p>Three different shapes for three different spots. Pick the one you keep coming back to.</p>
          </div>
          <div className="featured-grid">
            {featuredProducts.map((product) => <ProductCard product={product} key={product.id} featured />)}
          </div>
        </section>

        <section className="catalog section-pad page-gutter" id="catalog" aria-labelledby="catalog-title">
          <div className="catalog__heading section-heading reveal" data-reveal>
            <div><p className="eyebrow">The nursery / All plants</p><h2 id="catalog-title">Find your <em>plant.</em></h2></div>
            <p>Every plant in the nursery, in one place. Use a collection to narrow your view.</p>
          </div>
          <div className="filters" role="group" aria-label="Filter plants by collection">
            {['All plants', ...categories].map((item) => <button type="button" className={category === item ? 'filter is-active' : 'filter'} key={item} onClick={() => setCategory(item)} aria-pressed={category === item}>{item}</button>)}
          </div>
          <p className="catalog__count" aria-live="polite">Showing {visibleProducts.length} {visibleProducts.length === 1 ? 'plant' : 'plants'}{category !== 'All plants' && ` in ${category}`}</p>
          <div className="catalog-grid">
            {visibleProducts.map((product) => <ProductCard product={product} category={category} key={product.id} />)}
          </div>
        </section>

        <section className="care section-pad" id="care" aria-labelledby="care-title">
          <div className="care__inner page-gutter">
            <div className="section-heading"><p className="eyebrow">04 / Living together</p><h2 id="care-title">A little care<br /><em>goes a long way.</em></h2><p>Start by noticing your plant. Light, soil, and a small routine make it easier to learn what it needs.</p></div>
            <ol className="care-list">
              <li><span>01 / Light</span><div><h3>Notice the light</h3><p>Check where the sun reaches through the day before choosing a spot.</p></div></li>
              <li><span>02 / Water</span><div><h3>Feel the soil</h3><p>Check the top of the soil before watering. Different plants and rooms dry at different rates.</p></div></li>
              <li><span>03 / Time</span><div><h3>Keep looking</h3><p>Turn the pot now and then, and watch for new growth or changes in the leaves.</p></div></li>
            </ol>
          </div>
        </section>

        <section className="closing section-pad page-gutter" aria-labelledby="closing-title">
          <p className="eyebrow">Paradise Nursery / Your space, growing</p>
          <h2 id="closing-title">The room is still yours.<br /><em>It just feels a little more alive.</em></h2>
          <a className="button button--light" href="#catalog" onClick={() => setCategory('All plants')}>Explore the plants <ArrowIcon /></a>
          <span className="closing__ornament" aria-hidden="true">✳</span>
        </section>
      </main>
      <footer className="site-footer page-gutter"><a className="brand" href="#top"><span className="brand__mark" aria-hidden="true">✳</span><span>Paradise <em>Nursery</em></span></a><p>A little green. A different feeling.</p><a href="#top">Back to top ↑</a></footer>
      <CartItem open={cartOpen} onClose={() => setCartOpen(false)} />
    </>
  );
}

export default App;
