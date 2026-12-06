import { Suspense } from 'react';
import SupplyChainPage from '../../components/SupplyChainPage';

export default function SupplyChainRoute() {
  return (
    <Suspense fallback={null}>
      <SupplyChainPage />
    </Suspense>
  );
}
