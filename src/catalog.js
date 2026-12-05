import catalog from './catalog.json';

export const categories = [
  'Air Purifying Plants',
  'Aromatic Fragrant Plants',
  'Insect Repellent Plants',
  'Medicinal Plants',
  'Low Maintenance Plants',
];

export const products = catalog.map((product) => ({
  ...product,
  image: `${import.meta.env.BASE_URL}${product.image}`,
}));

export const featuredProducts = ['snake-plant', 'lavender', 'pothos']
  .map((id) => products.find((product) => product.id === id));

export const formatPrice = (amount) => new Intl.NumberFormat('en-US', {
  style: 'currency',
  currency: 'USD',
  maximumFractionDigits: 0,
}).format(amount);
