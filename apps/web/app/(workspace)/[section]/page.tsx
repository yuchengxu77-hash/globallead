import { notFound } from "next/navigation";
import { Companies } from "@/components/companies";
import { Dashboard, SectionPage } from "@/components/section-pages";
import { navigation } from "@/lib/navigation";

type Props = PageProps<"/[section]">;

export async function generateMetadata({ params }: Props) {
  const { section } = await params;
  return { title: navigation.find(item => item.key === section)?.label };
}

export default async function Page({ params }: Props) {
  const { section } = await params;
  const item = navigation.find(entry => entry.key === section);
  if (!item) notFound();
  if (item.key === "dashboard") return <Dashboard />;
  if (item.key === "companies") return <Companies />;
  return <SectionPage section={item.key} />;
}
