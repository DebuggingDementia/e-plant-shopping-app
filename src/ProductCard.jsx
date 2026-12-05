import { useSelector } from 'react-redux';
import { useState } from 'react';
import { useCommerce } from './commerce';
import { selectCartItems } from './CartSlice';
import { formatPrice } from './catalog';
import { ArrowIcon } from './Icons';
import ProductImage from './ProductImage';

function ProductCard({ product, featured = false, showDescription = false, category, onOpenDetails }) {
  const { addToCart } = useCommerce();
  const [error, setError] = useState('');
  const quantity = useSelector((state) => selectCartItems(state).find((item) => item.id === product.id)?.quantity ?? 0);
  const shownCategory = category && product.categories.includes(category) ? category : product.categories[0];

  return (
    <article className={`plant-card ${featured ? 'plant-card--featured' : ''} ${showDescription ? 'plant-card--catalog' : ''}`}>
      <button className="plant-card__image-wrap" type="button" onClick={() => onOpenDetails(product)} aria-label={`View ${product.name} details`}>
        <ProductImage src={product.image} name={product.name} width={600} height={690} />
        {quantity > 0 && <span className="plant-card__in-cart">{quantity} in cart</span>}
      </button>
      <div className="plant-card__details">
        <div>
          <p className="eyebrow plant-card__category">{shownCategory}</p>
          <h3 aria-label={product.name}><button type="button" className="plant-card__title-button" onClick={() => onOpenDetails(product)} aria-label={`View ${product.name} details`}>{product.name}</button></h3>
        </div>
        <p className="plant-card__price">{formatPrice(product.price, product.currency)}</p>
      </div>
      {showDescription && <p className="plant-card__description">{product.description}</p>}
      <button className="plant-card__action" type="button" onClick={async () => { try { await addToCart(product); setError(''); } catch (failure) { setError(failure.message); } }} disabled={!product.available} aria-label={`${quantity ? 'Add another' : 'Add'} ${product.name} to cart`}>
        <span>{!product.available ? 'Unavailable' : quantity ? 'Add another' : 'Add to cart'}</span><ArrowIcon />
      </button>{error && <p role="alert" className="form-error">{error}</p>}
    </article>
  );
}

export default ProductCard;
