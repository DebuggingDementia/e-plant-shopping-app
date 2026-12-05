import { useEffect, useRef, useState } from 'react';
import { categories, collectionIntroductions, formatPrice, products } from './catalog';
import { defaultFilters, filterProducts, filtersToSearch, readFilters, sortOptions } from './catalogFilters';
import ProductCard from './ProductCard';
import './CatalogPage.css';

const lowestPrice = Math.min(...products.map((product) => product.price));
const highestPrice = Math.max(...products.map((product) => product.price));

function FilterFields({ value, onChange }) {
  const toggleCategory = (category) => {
    onChange({ ...value, categories: value.categories.includes(category) ? value.categories.filter((item) => item !== category) : [...value.categories, category] });
  };
  const changePrice = (field, next) => {
    if (next === '' || /^\d+$/.test(next)) onChange({ ...value, [field]: next });
  };

  return <div className="filter-fields">
    <fieldset className="filter-fields__categories">
      <legend>Collections</legend>
      {categories.map((category) => <label className="category-choice" key={category}>
        <input type="checkbox" checked={value.categories.includes(category)} onChange={() => toggleCategory(category)} />
        <span>{category}</span><small>{products.filter((product) => product.categories.includes(category)).length}</small>
      </label>)}
    </fieldset>
    <fieldset className="filter-fields__price">
      <legend>Price range</legend>
      <p>From {formatPrice(lowestPrice)} to {formatPrice(highestPrice)} in the nursery.</p>
      <div className="price-inputs">
        <label>Min price <span><span aria-hidden="true">$</span><input type="number" min="0" step="1" inputMode="numeric" placeholder="Any" value={value.min} onChange={(event) => changePrice('min', event.target.value)} /></span></label>
        <label>Max price <span><span aria-hidden="true">$</span><input type="number" min="0" step="1" inputMode="numeric" placeholder="Any" value={value.max} onChange={(event) => changePrice('max', event.target.value)} /></span></label>
      </div>
      {value.min !== '' && value.max !== '' && Number(value.min) > Number(value.max) && <p className="price-error" role="alert">Maximum price must be at least the minimum.</p>}
    </fieldset>
  </div>;
}

function FilterDrawer({ value, onChange, onClose, onApply, search, sort }) {
  const dialogRef = useRef(null);
  const restoreFocusRef = useRef(null);
  const previewCount = filterProducts(products, { ...value, q: search, sort }).length;
  const invalidPrice = value.min !== '' && value.max !== '' && Number(value.min) > Number(value.max);

  useEffect(() => {
    const dialog = dialogRef.current;
    const previousOverflow = document.body.style.overflow;
    restoreFocusRef.current = document.activeElement;
    document.body.style.overflow = 'hidden';
    dialog.showModal();
    return () => {
      if (dialog.open) dialog.close();
      document.body.style.overflow = previousOverflow;
      restoreFocusRef.current?.focus();
    };
  }, []);

  return <dialog className="filter-dialog" ref={dialogRef} aria-labelledby="filter-dialog-title" onCancel={onClose} onClick={(event) => { if (event.target === dialogRef.current) onClose(); }}>
    <div className="filter-drawer">
      <div className="filter-drawer__header"><div><p className="eyebrow">Refine your search</p><h2 id="filter-dialog-title">Filters</h2></div><button type="button" className="filter-drawer__close" onClick={onClose} aria-label="Close filters">×</button></div>
      <p className="filter-drawer__hint">Selections apply when you show results.</p>
      <div className="filter-drawer__body"><FilterFields value={value} onChange={onChange} /></div>
      <div className="filter-drawer__footer"><button type="button" className="filter-drawer__reset" onClick={() => onChange({ categories: [], min: '', max: '' })}>Reset filters</button><button type="button" className="filter-drawer__apply" disabled={invalidPrice} onClick={onApply}>Show results ({previewCount})</button></div>
    </div>
  </dialog>;
}

function CatalogPage({ onOpenDetails }) {
  const [filters, setFilters] = useState(() => readFilters(window.location.search));
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [pending, setPending] = useState({ categories: [], min: '', max: '' });
  const visibleProducts = filterProducts(products, filters);
  const hasFilters = Boolean(filters.q.trim() || filters.categories.length || filters.min !== '' || filters.max !== '');
  const filterCount = filters.categories.length + Number(filters.min !== '') + Number(filters.max !== '');

  useEffect(() => {
    window.history.replaceState(window.history.state, '', `${window.location.pathname}?${filtersToSearch(filters)}`);
  }, [filters]);

  const update = (changes) => setFilters((current) => ({ ...current, ...changes }));
  const clearAll = () => setFilters((current) => ({ ...defaultFilters, sort: current.sort }));
  const openDrawer = () => {
    setPending({ categories: [...filters.categories], min: filters.min, max: filters.max });
    setDrawerOpen(true);
  };
  const applyDrawer = () => {
    update({ categories: pending.categories, min: pending.min, max: pending.max });
    setDrawerOpen(false);
  };
  const chips = [
    ...(filters.q.trim() ? [{ key: 'q', label: `Search: “${filters.q.trim()}”`, remove: () => update({ q: '' }) }] : []),
    ...filters.categories.map((category) => ({ key: category, label: category, remove: () => update({ categories: filters.categories.filter((item) => item !== category) }) })),
    ...(filters.min !== '' ? [{ key: 'min', label: `From ${formatPrice(Number(filters.min))}`, remove: () => update({ min: '' }) }] : []),
    ...(filters.max !== '' ? [{ key: 'max', label: `To ${formatPrice(Number(filters.max))}`, remove: () => update({ max: '' }) }] : []),
  ];

  return <main id="main" className="catalog-page">
    <div className="catalog-intro page-gutter">
      <div><p className="eyebrow">Paradise Nursery / The plant catalog</p><h1>Find your <em>kind of green.</em></h1><p>Search the nursery, narrow by collection or price, and take a closer look.</p></div>
      <p className="catalog-intro__count"><strong>{products.length}</strong><span>plants to explore</span></p>
    </div>
    <div className="catalog-shell page-gutter">
      <aside className="catalog-sidebar" aria-label="Catalog filters"><div className="catalog-sidebar__heading"><h2>Filter plants</h2>{hasFilters && <button type="button" onClick={clearAll}>Clear all</button>}</div><FilterFields value={filters} onChange={setFilters} /></aside>
      <div className="catalog-results">
        <div className="results-toolbar">
          <label className="catalog-search"><span className="visually-hidden">Search plants by name or description</span><svg viewBox="0 0 24 24" fill="none" aria-hidden="true"><circle cx="10.7" cy="10.7" r="6.7" stroke="currentColor" strokeWidth="1.7"/><path d="m16 16 5 5" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round"/></svg><input type="search" placeholder="Search plants" value={filters.q} onChange={(event) => update({ q: event.target.value })} /></label>
          <button className="mobile-filter-trigger" type="button" onClick={openDrawer} aria-haspopup="dialog">Filters{filterCount > 0 && <span>{filterCount}</span>}</button>
          <label className="catalog-sort">Sort by <select value={filters.sort} onChange={(event) => update({ sort: event.target.value })}>{sortOptions.map(([value, label]) => <option value={value} key={value}>{label}</option>)}</select></label>
        </div>
        <div className="results-meta"><p aria-live="polite">Showing {visibleProducts.length} of {products.length} plants</p>{filters.categories.length === 1 && <p className="results-meta__intro">{collectionIntroductions[filters.categories[0]]}</p>}</div>
        {chips.length > 0 && <div className="active-filters" aria-label="Active filters">{chips.map((chip) => <button type="button" className="filter-chip" key={chip.key} onClick={chip.remove} aria-label={`Remove ${chip.label} filter`}>{chip.label}<span aria-hidden="true">×</span></button>)}<button type="button" className="clear-filters" onClick={clearAll}>Clear all</button></div>}
        {visibleProducts.length ? <div className="catalog-results__grid">{visibleProducts.map((product) => <ProductCard product={product} key={product.id} showDescription category={filters.categories.length === 1 ? filters.categories[0] : undefined} onOpenDetails={onOpenDetails} />)}</div> : <div className="catalog-empty"><span aria-hidden="true">✳</span><h2>No plants match those choices.</h2><p>Try another name or adjust your filters to see more plants.</p><button type="button" className="button button--dark" onClick={clearAll}>Clear filters and search</button></div>}
      </div>
    </div>
    {drawerOpen && <FilterDrawer value={pending} onChange={setPending} onClose={() => setDrawerOpen(false)} onApply={applyDrawer} search={filters.q} sort={filters.sort} />}
  </main>;
}

export default CatalogPage;
