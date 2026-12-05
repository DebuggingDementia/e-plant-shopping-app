import { useEffect, useState } from 'react';

const fallback = `${import.meta.env.BASE_URL}images/product-fallback.svg`;

function ProductImage({ src, name, loading = 'lazy', className = '', width = 600, height = 690 }) {
  const [failed, setFailed] = useState(false);
  useEffect(() => setFailed(false), [src]);

  return <img className={className} src={failed ? fallback : src} alt={failed ? `Image unavailable for ${name}` : `${name} plant`} loading={loading} decoding="async" width={width} height={height} onError={() => setFailed(true)} />;
}

export default ProductImage;
