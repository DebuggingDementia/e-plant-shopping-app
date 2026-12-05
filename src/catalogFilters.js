export const defaultFilters = { q: '', categories: [], min: '', max: '', sort: 'default' };
export const sortOptions = [
  ['default', 'Catalog order'], ['name', 'Name A–Z'],
  ['price-asc', 'Price: low to high'], ['price-desc', 'Price: high to low'],
];
const validPrice = (value) => /^\d+$/.test(value);
export function readFilters(search) {
  const params = new URLSearchParams(search);
  const sort = params.get('sort');
  return {
    q: params.get('q') ?? '',
    categories: [...new Set(params.getAll('category'))].filter(Boolean),
    min: validPrice(params.get('min') ?? '') ? params.get('min') : '',
    max: validPrice(params.get('max') ?? '') ? params.get('max') : '',
    sort: sortOptions.some(([value]) => value === sort) ? sort : 'default',
  };
}
export function filtersToSearch(filters) {
  const params = new URLSearchParams({ view: 'catalog' });
  if (filters.q.trim()) params.set('q', filters.q.trim());
  for (const category of filters.categories) params.append('category', category);
  if (filters.min !== '') params.set('min', filters.min);
  if (filters.max !== '') params.set('max', filters.max);
  if (filters.sort !== 'default') params.set('sort', filters.sort);
  return params.toString();
}
