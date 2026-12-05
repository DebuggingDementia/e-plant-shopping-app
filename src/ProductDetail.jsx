import { useEffect, useRef, useState } from 'react';
import { useSelector } from 'react-redux';
import { useCommerce } from './commerce';
import { selectCartItems } from './CartSlice';
import { formatPrice } from './catalog';
import ProductImage from './ProductImage';
import './ProductDetail.css';

function ProductDetail({ product, onClose }) {
  const dialogRef = useRef(null);
  const restoreFocusRef = useRef(null);
  const [quantity, setQuantity] = useState(1);
  const { addToCart } = useCommerce();
  const [error, setError] = useState('');
  const [activeImage, setActiveImage] = useState(0);
  const inCart = useSelector((state) => selectCartItems(state).find((item) => item.id === product.id)?.quantity ?? 0);

  useEffect(() => {
    const dialog = dialogRef.current;
    const oldOverflow = document.body.style.overflow;
    restoreFocusRef.current = document.activeElement;
    document.body.style.overflow = 'hidden';
    dialog.showModal();
    return () => {
      if (dialog.open) dialog.close();
      document.body.style.overflow = oldOverflow;
      restoreFocusRef.current?.focus();
    };
  }, []);

  const addSelected = async () => {
    try { await addToCart(product, quantity); onClose(); }
    catch (failure) { setError(failure.message); }
  };

  return (
    <dialog ref={dialogRef} className="detail-dialog" aria-labelledby="detail-title" onCancel={onClose} onClick={(event) => { if (event.target === dialogRef.current) onClose(); }}>
      <div className="detail-panel">
        <button className="detail-close" type="button" onClick={onClose} aria-label={`Close ${product.name} details`}>×</button>
        <div className="detail-panel__image"><ProductImage src={product.images?.[activeImage]?.url || product.image} name={product.name} loading="eager" width={700} height={800} />{product.images?.length > 1 && <div className="detail-gallery">{product.images.map((image, index) => <button key={image.url} type="button" onClick={() => setActiveImage(index)} aria-label={`View image ${index + 1} of ${product.name}`} aria-pressed={activeImage === index}><img src={image.url} alt={image.alt} width="64" height="72" /></button>)}</div>}</div>
        <div className="detail-panel__content">
          <p className="eyebrow">Paradise Nursery / Plant details</p>
          <h2 id="detail-title">{product.name}</h2>
          <p className="detail-panel__price">{formatPrice(product.price, product.currency)}</p>
          <p className="detail-panel__description">{product.full_description || product.description}</p>{['botanical_name', 'light_needs', 'watering_guidance', 'size_information', 'pet_safety'].filter((field) => product[field]).map((field) => <p key={field}><strong>{field.replaceAll('_', ' ')}:</strong> {product[field]}</p>)}<p aria-live="polite">{product.available ? `${product.stock_quantity} available` : 'Currently unavailable'}</p>
          <div className="detail-panel__categories"><span>Collections</span><ul>{product.categories.map((category) => <li key={category}>{category}</li>)}</ul></div>
          {inCart > 0 && <p className="detail-panel__in-cart">{inCart} already in your cart</p>}
          <div className="detail-panel__purchase">
            <div className="detail-quantity" role="group" aria-label={`${product.name} quantity`}><button type="button" onClick={() => setQuantity((value) => Math.max(1, value - 1))} aria-label={`Decrease ${product.name} quantity`} disabled={quantity === 1}>−</button><output aria-live="polite">{quantity}</output><button type="button" onClick={() => setQuantity((value) => Math.min(product.stock_quantity, value + 1))} disabled={!product.available || quantity >= product.stock_quantity} aria-label={`Increase ${product.name} quantity`}>+</button></div>
            <button className="detail-add" type="button" onClick={addSelected} disabled={!product.available}>Add {quantity} to cart <span>{formatPrice(product.price * quantity, product.currency)}</span></button>
          </div>{error && <p role="alert" className="form-error">{error}</p>}
        </div>
      </div>
    </dialog>
  );
}

export default ProductDetail;
