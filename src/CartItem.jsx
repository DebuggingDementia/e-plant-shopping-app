import { useEffect, useRef } from 'react';
import { useDispatch, useSelector } from 'react-redux';
import { removeItem, selectCartItems, selectCartQuantity, selectCartTotal, updateQuantity } from './CartSlice';
import { formatPrice } from './catalog';
import ProductImage from './ProductImage';
import './CartItem.css';

function CartItem({ open, onClose }) {
  const dialogRef = useRef(null);
  const dispatch = useDispatch();
  const items = useSelector(selectCartItems);
  const quantity = useSelector(selectCartQuantity);
  const total = useSelector(selectCartTotal);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (open && !dialog.open) dialog.showModal();
    if (!open && dialog.open) dialog.close();
  }, [open]);

  return (
    <dialog className="cart-dialog" ref={dialogRef} onClose={onClose} onCancel={onClose} onClick={(event) => { if (event.target === dialogRef.current) onClose(); }} aria-labelledby="cart-title">
      <div className="cart-panel">
        <div className="cart-panel__header"><div><p className="eyebrow">Your selection</p><h2 id="cart-title">Your cart <span>({quantity})</span></h2></div><button className="cart-close" type="button" onClick={onClose} aria-label="Close cart">×</button></div>
        {items.length ? <div className="cart-panel__items">{items.map((item) => <article className="cart-line" key={item.id}>
          <ProductImage src={item.image} name={item.name} width={120} height={140} />
          <div className="cart-line__body"><div className="cart-line__top"><h3>{item.name}</h3><strong>{formatPrice(item.price * item.quantity)}</strong></div><p>{formatPrice(item.price)} each</p>
            <div className="cart-line__actions"><div className="quantity-control" aria-label={`${item.name} quantity`}><button type="button" aria-label={`Decrease ${item.name} quantity`} onClick={() => dispatch(updateQuantity({ id: item.id, quantity: item.quantity - 1 }))}>−</button><span aria-live="polite">{item.quantity}</span><button type="button" aria-label={`Increase ${item.name} quantity`} onClick={() => dispatch(updateQuantity({ id: item.id, quantity: item.quantity + 1 }))}>+</button></div><button className="remove-button" type="button" onClick={() => dispatch(removeItem(item.id))} aria-label={`Remove ${item.name} from cart`}>Remove</button></div>
          </div>
        </article>)}</div> : <div className="cart-empty"><span aria-hidden="true">✳</span><h3>Room for something green.</h3><p>Your cart is empty. Explore the nursery and see what catches your eye.</p><button type="button" className="button button--dark" onClick={onClose}>Explore plants</button></div>}
        <div className="cart-panel__footer"><div className="cart-panel__total"><span>Subtotal · {quantity} {quantity === 1 ? 'plant' : 'plants'}</span><strong>{formatPrice(total)}</strong></div><p>Checkout is not available in this demo.</p><button type="button" className="cart-panel__continue" onClick={onClose}>Continue shopping <span aria-hidden="true">↗</span></button></div>
      </div>
    </dialog>
  );
}

export default CartItem;
