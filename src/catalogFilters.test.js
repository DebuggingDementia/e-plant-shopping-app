import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { filterProducts, filtersToSearch, readFilters } from './catalogFilters.js';

const products = JSON.parse(readFileSync(new URL('./catalog.json', import.meta.url), 'utf8'));

test('search, category, and price filters work together without duplicate plants', () => {
  const filters = {
    q: 'plant',
    categories: ['Air Purifying Plants', 'Low Maintenance Plants'],
    min: '14',
    max: '20',
    sort: 'default',
  };
  const result = filterProducts(products, filters);
  assert.deepEqual(result.map((product) => product.name), ['Snake Plant', 'Rubber Plant', 'Cast Iron Plant', 'Succulents']);
  assert.equal(new Set(result.map((product) => product.id)).size, result.length);
  assert.deepEqual(filterProducts(products, { ...filters, q: 'formaldehyde' }).map((product) => product.name), []);
  assert.deepEqual(filterProducts(products, { ...filters, q: 'toxins' }).map((product) => product.name), ['Boston Fern', 'Rubber Plant']);
});

test('sorting preserves catalog order by default and formats shareable filters', () => {
  const base = { q: '', categories: [], min: '', max: '', sort: 'default' };
  assert.equal(filterProducts(products, base)[0].name, 'Snake Plant');
  assert.equal(filterProducts(products, { ...base, sort: 'name' })[0].name, 'Aglaonema');
  assert.equal(filterProducts(products, { ...base, sort: 'price-asc' })[0].name, 'Marigold');
  assert.equal(filterProducts(products, { ...base, sort: 'price-desc' })[0].name, 'ZZ Plant');
  const selected = { q: 'mint', categories: ['Medicinal Plants'], min: '12', max: '15', sort: 'price-desc' };
  assert.deepEqual(readFilters(`?${filtersToSearch(selected)}`), selected);
  assert.deepEqual(readFilters('?view=catalog&category=Unknown&min=-5&sort=unknown'), base);
});
