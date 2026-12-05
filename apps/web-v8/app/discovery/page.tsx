import { Suspense } from 'react';
import DiscoveryPage from '../../components/DiscoveryPage';

export default function DiscoveryRoute() {
  return (
    <Suspense fallback={<div style={{ padding: 24 }}>加载中…</div>}>
      <DiscoveryPage />
    </Suspense>
  );
}
