import { useEffect, useRef, useState } from 'react';
import { useDispatch, useSelector } from 'react-redux';
import { addItem, selectCartItems } from './CartSlice';
import { formatPrice } from './catalog';
import ProductImage from './ProductImage';
import './ProductDetail.css';

function ProductDetail({ product, onClose }) {
  const dialogRef = useRef(null);
  const restoreFocusRef = useRef(null);
  const [quantity, setQuantity] = useState(1);
  const dispatch = useDispatch();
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

  const addToCart = () => {
    dispatch(addItem({ ...product, quantity }));
    onClose();
  };

  return (
    <dialog ref={dialogRef} className="detail-dialog" aria-labelledby="detail-title" onCancel={onClose} onClick={(event) => { if (event.target === dialogRef.current) onClose(); }}>
      <div className="detail-panel">
        <button className="detail-close" type="button" onClick={onClose} aria-label={`Close ${product.name} details`}>×</button>
        <div className="detail-panel__image"><ProductImage src={product.image} name={product.name} loading="eager" width={700} height={800} /></div>
        <div className="detail-panel__content">
          <p className="eyebrow">Paradise Nursery / Plant details</p>
          <h2 id="detail-title">{product.name}</h2>
          <p className="detail-panel__price">{formatPrice(product.price)}</p>
          <p className="detail-panel__description">{product.description}</p>
          <div className="detail-panel__categories"><span>Collections</span><ul>{product.categories.map((category) => <li key={category}>{category}</li>)}</ul></div>
          {inCart > 0 && <p className="detail-panel__in-cart">{inCart} already in your cart</p>}
          <div className="detail-panel__purchase">
            <div className="detail-quantity" role="group" aria-label={`${product.name} quantity`}><button type="button" onClick={() => setQuantity((value) => Math.max(1, value - 1))} aria-label={`Decrease ${product.name} quantity`} disabled={quantity === 1}>−</button><output aria-live="polite">{quantity}</output><button type="button" onClick={() => setQuantity((value) => value + 1)} aria-label={`Increase ${product.name} quantity`}>+</button></div>
            <button className="detail-add" type="button" onClick={addToCart}>Add {quantity} to cart <span>{formatPrice(product.price * quantity)}</span></button>
          </div>
        </div>
      </div>
    </dialog>
  );
}

export default ProductDetail;
