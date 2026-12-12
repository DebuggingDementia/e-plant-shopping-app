import { useEffect } from 'react';

import ProductCard from './ProductCard';
import { ArrowIcon } from './Icons';
import { track } from './tracking';

const image = (name) => `${import.meta.env.BASE_URL}images/editorial/${name}.jpg`;
const catalogHref = (category) => `${import.meta.env.BASE_URL}?view=catalog${category ? `&category=${encodeURIComponent(category)}` : ''}`;

function HomePage({ onNavigateCatalog, onOpenDetails, products, categories, categorySlugs }) {
  const featuredProducts = ['snake-plant', 'lavender', 'pothos'].map((id) => products.find((product) => product.id === id)).filter(Boolean);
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
    <main id="main">
      <section className="hero" id="top" aria-labelledby="hero-title">
        <img className="hero__image" src={image('hero-room')} alt="A leafy plant beside a chair in a sunlit living room" loading="eager" width="1800" height="1013" />
        <div className="hero__shade" />
        <div className="hero__content page-gutter">
          <p className="eyebrow hero__eyebrow">Paradise Nursery</p>
          <h1 id="hero-title">A little green.<br /><em>A different feeling.</em></h1>
          <p className="hero__copy">The room you know, with something new to notice. Find a plant that feels at home with you.</p>
          <a className="button button--light" href={catalogHref()} onClick={(event) => onNavigateCatalog(event)}>Find your plant <ArrowIcon /></a>
        </div>
        <div className="hero__foot page-gutter"><a href="#featured">Take a look around <span aria-hidden="true">↓</span></a></div>
      </section>

      <section className="featured section-pad page-gutter" id="featured" aria-labelledby="featured-title">
        <div className="featured__heading">
          <h2 id="featured-title">Which plant <em>feels right?</em></h2>
          <div className="featured__intro"><p>Start with Snake Plant, Lavender, and Pothos. Open a plant for details or add it straight to your cart.</p><a className="text-link" href={catalogHref()} onClick={(event) => onNavigateCatalog(event)}>Shop all plants <ArrowIcon /></a></div>
        </div>
        <div className="featured-grid">
          {featuredProducts.map((product) => <ProductCard product={product} key={product.id} featured onOpenDetails={onOpenDetails} />)}
        </div>
      </section>

      <section className="story section-pad page-gutter" id="story" aria-labelledby="story-title">
        <div className="story__heading">
          <h2 id="story-title">Where will <em>it live?</em></h2>
          <p>Beside your notes, on a sunny shelf, or near a favorite chair. Start with a spot you already enjoy.</p>
        </div>
        <div className="scene-grid reveal" data-reveal>
          <figure className="scene scene--desk"><div className="scene__image"><img src={image('desk')} alt="A leafy plant on a wooden desk beside a notebook" loading="lazy" decoding="async" width="768" height="1152" /></div><figcaption><strong>The desk</strong><span>A plant beside your notes.</span></figcaption></figure>
          <figure className="scene scene--shelf"><div className="scene__image"><img src={image('shelf')} alt="Small potted plants on a sunny wooden shelf" loading="lazy" decoding="async" width="768" height="1152" /></div><figcaption><strong>The sunny shelf</strong><span>A spot that catches the light.</span></figcaption></figure>
          <figure className="scene scene--corner"><div className="scene__image"><img src={image('corner')} alt="A potted plant in a quiet reading corner" loading="lazy" decoding="async" width="768" height="1152" /></div><figcaption><strong>The quiet corner</strong><span>Green beside a place to sit.</span></figcaption></figure>
        </div>
      </section>

      <section className="collections section-pad" id="collections" aria-labelledby="collections-title">
        <div className="collections__inner page-gutter">
          <div className="collections__heading">
            <h2 id="collections-title">Find your kind of <em>green.</em></h2>
            <p>Choose a collection, then compare the plants in it.</p>
            <a className="text-link" href={catalogHref()} onClick={(event) => onNavigateCatalog(event)}>See all {products.length} plants <ArrowIcon /></a>
          </div>
          <div className="collection-list" aria-label="Plant collections">
            {categories.map((item) => (
              <a href={catalogHref(item)} className="collection-link" key={item} onClick={(event) => { track('category_selected', { route: 'catalog', category_slug: categorySlugs[item] }); onNavigateCatalog(event, item); }}>
                <span>{item}</span><span className="collection-link__count">{products.filter((product) => product.categories.includes(item)).length} plants</span><ArrowIcon />
              </a>
            ))}
          </div>
        </div>
      </section>

      <section className="care section-pad" id="care" aria-labelledby="care-title">
        <div className="care__inner page-gutter">
          <div className="care__intro"><h2 id="care-title">Start with <em>the spot.</em></h2><p>Once you bring a plant home, notice how the light and soil change in its new place.</p></div>
          <ul className="care-list">
            <li><h3>Notice the light</h3><p>Check where the sun reaches through the day before choosing a spot.</p></li>
            <li><h3>Feel the soil</h3><p>Check the top of the soil before watering. Different plants and rooms dry at different rates.</p></li>
            <li><h3>Keep looking</h3><p>Turn the pot now and then, and watch for new growth or changes in the leaves.</p></li>
          </ul>
        </div>
      </section>

      <section className="closing section-pad page-gutter" aria-labelledby="closing-title">
        <h2 id="closing-title">Your room, your kind of <em>green.</em></h2>
        <a className="button button--light" href={catalogHref()} onClick={(event) => onNavigateCatalog(event)}>Explore all plants <ArrowIcon /></a>
        <span className="closing__ornament" aria-hidden="true">✳</span>
      </section>
    </main>
  );
}

export default HomePage;
