import { categories } from './catalogMeta.js';

export const defaultFilters = { q: '', categories: [], min: '', max: '', sort: 'default' };
export const sortOptions = [
  ['default', 'Catalog order'],
  ['name', 'Name A–Z'],
  ['price-asc', 'Price: low to high'],
  ['price-desc', 'Price: high to low'],
];

const validPrice = (value) => /^\d+$/.test(value);

export function readFilters(search) {
  const params = new URLSearchParams(search);
  const sort = params.get('sort');
  return {
    q: params.get('q') ?? '',
    categories: [...new Set(params.getAll('category'))].filter((category) => categories.includes(category)),
    min: validPrice(params.get('min') ?? '') ? params.get('min') : '',
    max: validPrice(params.get('max') ?? '') ? params.get('max') : '',
    sort: sortOptions.some(([value]) => value === sort) ? sort : 'default',
  };
}

export function filtersToSearch(filters) {
  const params = new URLSearchParams();
  params.set('view', 'catalog');
  if (filters.q.trim()) params.set('q', filters.q.trim());
  for (const category of categories) if (filters.categories.includes(category)) params.append('category', category);
  if (filters.min !== '') params.set('min', filters.min);
  if (filters.max !== '') params.set('max', filters.max);
  if (filters.sort !== 'default') params.set('sort', filters.sort);
  return params.toString();
}

export function filterProducts(products, filters) {
  const query = filters.q.trim().toLocaleLowerCase();
  const min = filters.min === '' ? -Infinity : Number(filters.min);
  const max = filters.max === '' ? Infinity : Number(filters.max);
  const result = products.filter((product) =>
    (!query || `${product.name} ${product.description}`.toLocaleLowerCase().includes(query)) &&
    (!filters.categories.length || filters.categories.some((category) => product.categories.includes(category))) &&
    product.price >= min && product.price <= max
  );
  const originalIndex = new Map(products.map((product, index) => [product.id, index]));
  if (filters.sort === 'name') result.sort((a, b) => a.name.localeCompare(b.name) || originalIndex.get(a.id) - originalIndex.get(b.id));
  if (filters.sort === 'price-asc') result.sort((a, b) => a.price - b.price || originalIndex.get(a.id) - originalIndex.get(b.id));
  if (filters.sort === 'price-desc') result.sort((a, b) => b.price - a.price || originalIndex.get(a.id) - originalIndex.get(b.id));
  return result;
}
