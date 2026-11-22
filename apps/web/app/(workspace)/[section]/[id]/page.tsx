import { notFound } from "next/navigation";
import { SalesDetail } from "@/components/sales-workspace";

export default async function DetailPage({ params }: PageProps<"/[section]/[id]">) {
  const { section, id } = await params;
  if ((section !== "contacts" && section !== "emails" && section !== "tasks") || !/^[a-f0-9-]{36}$/i.test(id)) notFound();
  return <SalesDetail key={id} section={section} id={id} />;
}
