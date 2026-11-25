import { notFound } from "next/navigation";
import { CatalogProfile } from "@/components/catalog";
import { SalesDetail } from "@/components/sales-workspace";

export default async function DetailPage({ params }: PageProps<"/[section]/[id]">) {
  const { section, id } = await params;
  if (section === "companies" && /^[0-9a-f-]{36}$/i.test(id)) return <CatalogProfile key={id} id={id} />;
  if ((section !== "contacts" && section !== "emails" && section !== "tasks") || !/^[a-f0-9-]{36}$/i.test(id)) notFound();
  return <SalesDetail key={id} section={section} id={id} />;
}
