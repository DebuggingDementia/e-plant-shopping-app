import catalog from './catalog.json';
export { categories, collectionIntroductions } from './catalogMeta';

export const products = catalog.map((product) => ({
  ...product,
  image: `${import.meta.env.BASE_URL}${product.image}`,
}));

export const featuredProducts = ['snake-plant', 'lavender', 'pothos']
  .map((id) => products.find((product) => product.id === id));

const currencyFormatter = new Intl.NumberFormat('en-US', {
  style: 'currency',
  currency: 'USD',
  maximumFractionDigits: 0,
});

export const formatPrice = (amount) => currencyFormatter.format(amount);
