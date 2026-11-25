import { notFound } from "next/navigation";
import { Catalog } from "@/components/catalog";
import { Companies } from "@/components/companies";
import { Dashboard, SectionPage } from "@/components/section-pages";
import { navigation } from "@/lib/navigation";

type Props = PageProps<"/[section]">;

export async function generateMetadata({ params }: Props) {
  const { section } = await params;
  return { title: navigation.find(item => item.key === section)?.label };
}

export default async function Page({ params, searchParams }: Props) {
  const { section } = await params;
  if (section === "ai-lead-gen") return <SectionPage section="search" />;
  if (section === "outreach") return <SectionPage section="emails" />;
  if (section === "analytics") return <SectionPage section="usage" />;
  const item = navigation.find(entry => entry.key === section);
  if (!item) notFound();
  if (item.key === "dashboard") return <Dashboard />;
  if (item.key === "companies") return (await searchParams).company ? <Companies /> : <Catalog />;
  if (item.key === "crm") return <Companies />;
  return <SectionPage section={item.key} />;
}
