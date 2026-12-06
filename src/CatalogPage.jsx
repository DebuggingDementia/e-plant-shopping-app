import { useEffect, useRef, useState } from 'react';
import { collectionIntroductions, formatPrice } from './catalog';
import { defaultFilters, filtersToSearch, readFilters, sortOptions } from './catalogFilters';
import { api } from './api';
import { track } from './tracking';
import ProductCard from './ProductCard';
import './CatalogPage.css';

function FilterFields({ value, onChange, products, categories }) {
  const toggleCategory = (category) => onChange({ ...value, categories: value.categories.includes(category) ? value.categories.filter((item) => item !== category) : [...value.categories, category] });
  const changePrice = (field, next) => { if (next === '' || /^\d+$/.test(next)) onChange({ ...value, [field]: next }); };
  const prices = products.map((product) => Number(product.price));
  return <div className="filter-fields">
    <fieldset className="filter-fields__categories"><legend>Collections</legend>{categories.map((category) => <label className="category-choice" key={category}><input type="checkbox" checked={value.categories.includes(category)} onChange={() => toggleCategory(category)} /><span>{category}</span><small>{products.filter((product) => product.categories.includes(category)).length}</small></label>)}</fieldset>
    <fieldset className="filter-fields__price"><legend>Price range</legend>{prices.length > 0 && <p>From {formatPrice(Math.min(...prices))} to {formatPrice(Math.max(...prices))} in the nursery.</p>}
      <div className="price-inputs"><label>Min price <span><span aria-hidden="true">$</span><input type="number" min="0" step="1" inputMode="numeric" placeholder="Any" value={value.min} onChange={(event) => changePrice('min', event.target.value)} /></span></label><label>Max price <span><span aria-hidden="true">$</span><input type="number" min="0" step="1" inputMode="numeric" placeholder="Any" value={value.max} onChange={(event) => changePrice('max', event.target.value)} /></span></label></div>
      {value.min !== '' && value.max !== '' && Number(value.min) > Number(value.max) && <p className="price-error" role="alert">Maximum price must be at least the minimum.</p>}
    </fieldset>
  </div>;
}

function FilterDrawer({ value, onChange, onClose, onApply, products, categories, resultCount }) {
  const dialogRef = useRef(null);
  useEffect(() => { const dialog = dialogRef.current; const prior = document.activeElement; const overflow = document.body.style.overflow; document.body.style.overflow = 'hidden'; dialog.showModal(); return () => { if (dialog.open) dialog.close(); document.body.style.overflow = overflow; prior?.focus(); }; }, []);
  const invalid = value.min !== '' && value.max !== '' && Number(value.min) > Number(value.max);
  return <dialog className="filter-dialog" ref={dialogRef} aria-labelledby="filter-dialog-title" onCancel={onClose} onClick={(event) => { if (event.target === dialogRef.current) onClose(); }}><div className="filter-drawer"><div className="filter-drawer__header"><div><p className="eyebrow">Refine your search</p><h2 id="filter-dialog-title">Filters</h2></div><button type="button" className="filter-drawer__close" onClick={onClose} aria-label="Close filters">×</button></div><p className="filter-drawer__hint">Selections apply when you show results.</p><div className="filter-drawer__body"><FilterFields value={value} onChange={onChange} products={products} categories={categories} /></div><div className="filter-drawer__footer"><button type="button" className="filter-drawer__reset" onClick={() => onChange({ categories: [], min: '', max: '' })}>Reset filters</button><button type="button" className="filter-drawer__apply" disabled={invalid} onClick={onApply}>Show results{resultCount != null ? ` (${resultCount})` : ''}</button></div></div></dialog>;
}

function CatalogPage({ onOpenDetails, products, categories, categorySlugs }) {
  const [filters, setFilters] = useState(() => readFilters(window.location.search));
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [pending, setPending] = useState({ categories: [], min: '', max: '' });
  const [results, setResults] = useState([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [pendingCount, setPendingCount] = useState(null);
  const hasFilters = Boolean(filters.q.trim() || filters.categories.length || filters.min !== '' || filters.max !== '');
  const filterCount = filters.categories.length + Number(filters.min !== '') + Number(filters.max !== '');
  const queryFor = (value, pageNumber = 1) => { const params = new URLSearchParams(filtersToSearch(value)); params.delete('view'); params.set('page', pageNumber); params.set('page_size', 12); return params; };
  useEffect(() => { window.history.replaceState(window.history.state, '', `${window.location.pathname}?${filtersToSearch(filters)}`); }, [filters]);
  useEffect(() => {
    if (filters.min !== '' && filters.max !== '' && Number(filters.min) > Number(filters.max)) return;
    const controller = new AbortController();
    const timeout = setTimeout(async () => { setLoading(true); try { const data = await api(`products/?${queryFor(filters, page)}`, { signal: controller.signal }); setResults(data.results); setCount(data.count); setError(''); if (filters.q.trim()) track('search_performed', { route: 'catalog', query_length: Math.min(200, filters.q.trim().length), result_count: Math.min(10000, data.count) }); } catch (failure) { if (failure.name !== 'AbortError') setError(failure.message); } finally { if (!controller.signal.aborted) setLoading(false); } }, filters.q ? 220 : 0);
    return () => { clearTimeout(timeout); controller.abort(); };
  }, [filters, page]);
  useEffect(() => {
    if (!drawerOpen) return;
    const controller = new AbortController();
    const timeout = setTimeout(async () => { try { const data = await api(`products/?${queryFor({ ...filters, ...pending }, 1)}`, { signal: controller.signal }); setPendingCount(data.count); } catch { setPendingCount(null); } }, 150);
    return () => { clearTimeout(timeout); controller.abort(); };
  }, [pending, drawerOpen, filters]);
  const update = (changes) => { if (changes.categories) for (const category of changes.categories) if (!filters.categories.includes(category) && categorySlugs[category]) track('category_selected', { route: 'catalog', category_slug: categorySlugs[category] }); setPage(1); setFilters((current) => ({ ...current, ...changes })); };
  const clearAll = () => { setPage(1); setFilters((current) => ({ ...defaultFilters, sort: current.sort })); };
  const openDrawer = () => { setPending({ categories: [...filters.categories], min: filters.min, max: filters.max }); setDrawerOpen(true); };
  const chips = [
    ...(filters.q.trim() ? [{ key: 'q', label: `Search: “${filters.q.trim()}”`, remove: () => update({ q: '' }) }] : []),
    ...filters.categories.map((category) => ({ key: category, label: category, remove: () => update({ categories: filters.categories.filter((item) => item !== category) }) })),
    ...(filters.min !== '' ? [{ key: 'min', label: `From ${formatPrice(Number(filters.min))}`, remove: () => update({ min: '' }) }] : []),
    ...(filters.max !== '' ? [{ key: 'max', label: `To ${formatPrice(Number(filters.max))}`, remove: () => update({ max: '' }) }] : []),
  ];
  return <main id="main" className="catalog-page"><div className="catalog-intro page-gutter"><div><p className="eyebrow">Paradise Nursery / The plant catalog</p><h1>Find your <em>kind of green.</em></h1><p>Search the nursery, narrow by collection or price, and take a closer look.</p></div><p className="catalog-intro__count"><strong>{products.length}</strong><span>plants to explore</span></p></div><div className="catalog-shell page-gutter"><aside className="catalog-sidebar" aria-label="Catalog filters"><div className="catalog-sidebar__heading"><h2>Filter plants</h2>{hasFilters && <button type="button" onClick={clearAll}>Clear all</button>}</div><FilterFields value={filters} onChange={(value) => update(value)} products={products} categories={categories} /></aside><div className="catalog-results"><div className="results-toolbar"><label className="catalog-search"><span className="visually-hidden">Search plants by name or description</span><svg viewBox="0 0 24 24" fill="none" aria-hidden="true"><circle cx="10.7" cy="10.7" r="6.7" stroke="currentColor" strokeWidth="1.7"/><path d="m16 16 5 5" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round"/></svg><input type="search" placeholder="Search plants" value={filters.q} onChange={(event) => update({ q: event.target.value })} /></label><button className="mobile-filter-trigger" type="button" onClick={openDrawer} aria-haspopup="dialog">Filters{filterCount > 0 && <span>{filterCount}</span>}</button><label className="catalog-sort">Sort by <select value={filters.sort} onChange={(event) => update({ sort: event.target.value })}>{sortOptions.map(([value, label]) => <option value={value} key={value}>{label}</option>)}</select></label></div><div className="results-meta"><p aria-live="polite">{loading ? 'Finding plants…' : `Showing ${results.length} of ${count} ${count === 1 ? 'plant' : 'plants'}`}</p>{filters.categories.length === 1 && <p className="results-meta__intro">{collectionIntroductions[filters.categories[0]]}</p>}</div>{chips.length > 0 && <div className="active-filters" aria-label="Active filters">{chips.map((chip) => <button type="button" className="filter-chip" key={chip.key} onClick={chip.remove} aria-label={`Remove ${chip.label} filter`}>{chip.label}<span aria-hidden="true">×</span></button>)}<button type="button" className="clear-filters" onClick={clearAll}>Clear all</button></div>}{error ? <div className="catalog-empty" role="alert"><h2>Plants could not be loaded.</h2><p>{error}</p><button type="button" className="button button--dark" onClick={() => update({})}>Retry</button></div> : results.length ? <><div className="catalog-results__grid">{results.map((product) => <ProductCard product={product} key={product.id} showDescription category={filters.categories.length === 1 ? filters.categories[0] : undefined} onOpenDetails={onOpenDetails} />)}</div><div className="catalog-pagination"><button type="button" disabled={page === 1} onClick={() => setPage((value) => value - 1)}>Previous</button><span>Page {page} of {Math.max(1, Math.ceil(count / 12))}</span><button type="button" disabled={page * 12 >= count} onClick={() => setPage((value) => value + 1)}>Next</button></div></> : !loading && <div className="catalog-empty"><span aria-hidden="true">✳</span><h2>No plants match those choices.</h2><p>Try another name or adjust your filters.</p><button type="button" className="button button--dark" onClick={clearAll}>Clear filters and search</button></div>}</div></div>{drawerOpen && <FilterDrawer value={pending} onChange={setPending} onClose={() => setDrawerOpen(false)} onApply={() => { update(pending); setDrawerOpen(false); }} products={products} categories={categories} resultCount={pendingCount} />}</main>;
}
export default CatalogPage;
