import CompanyProfilePage from '../../../components/CompanyProfilePage';

export default async function CompanyProfileRoute({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  return <CompanyProfilePage rawId={id} />;
}
