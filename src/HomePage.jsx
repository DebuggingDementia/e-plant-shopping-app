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
              <a className="text-link" href={catalogHref()} onClick={(event) => onNavigateCatalog(event)}>See all {products.length} plants <ArrowIcon /></a>
            </div>
            <div className="collection-list" aria-label="Plant collections">
              {categories.map((item, index) => (
                <a href={catalogHref(item)} className="collection-link" key={item} onClick={(event) => { track('category_selected', { route: 'catalog', category_slug: categorySlugs[item] }); onNavigateCatalog(event, item); }}>
                  <span className="collection-link__number">0{index + 1}</span><span>{item}</span><span className="collection-link__count">{products.filter((product) => product.categories.includes(item)).length.toString().padStart(2, '0')} plants</span><ArrowIcon />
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
            {featuredProducts.map((product) => <ProductCard product={product} key={product.id} featured onOpenDetails={onOpenDetails} />)}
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
          <a className="button button--light" href={catalogHref()} onClick={(event) => onNavigateCatalog(event)}>Explore the plants <ArrowIcon /></a>
          <span className="closing__ornament" aria-hidden="true">✳</span>
        </section>
    </main>
  );
}

export default HomePage;
