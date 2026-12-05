import test from 'node:test';
import assert from 'node:assert/strict';
import { filtersToSearch, readFilters } from './catalogFilters.js';

test('catalog filters round-trip through shareable URL parameters', () => {
  const selected = { q: 'mint', categories: ['Medicinal Plants', 'A New Collection'], min: '12', max: '15', sort: 'price-desc' };
  assert.deepEqual(readFilters(`?${filtersToSearch(selected)}`), selected);
  assert.deepEqual(readFilters('?view=catalog&min=-5&sort=unknown'), { q: '', categories: [], min: '', max: '', sort: 'default' });
});
