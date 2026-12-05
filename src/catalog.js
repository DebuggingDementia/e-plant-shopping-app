export { collectionIntroductions } from './catalogMeta';
export const formatPrice = (amount, currency = 'USD') => new Intl.NumberFormat('en-US', { style: 'currency', currency, minimumFractionDigits: 2 }).format(Number(amount));
