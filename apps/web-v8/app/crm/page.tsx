import { Suspense } from 'react';
import CRMPage from '../../components/CRMPage';

export default function CrmRoute() {
  return (
    <Suspense fallback={null}>
      <CRMPage />
    </Suspense>
  );
}
