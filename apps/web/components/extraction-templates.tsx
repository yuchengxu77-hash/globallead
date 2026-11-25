"use client";

import { useEffect, useState, type FormEvent } from "react";
import { api } from "@/lib/api";
import { Button } from "./ui/button";
import { useCopy } from "@/lib/preferences";
import { PageHeader } from "./page-ui";

type Template = { id: string; title: string; version: string; description?: string; locales: string[] };
type Preview = { template: { title: string; version: string }; evidence: Record<string, unknown> };
type Revision = { template_id: string; version: number; published_at?: string | null };

export function ExtractionTemplates() {
  const t = useCopy();
  const [templates, setTemplates] = useState<Template[]>();
  const [listError, setListError] = useState("");
  const [error, setError] = useState("");
  const [preview, setPreview] = useState<Preview>();
  const [draftText, setDraftText] = useState("");
  const [revisions, setRevisions] = useState<Revision[]>([]);
  const [selectedRevision, setSelectedRevision] = useState<Revision>();
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    api<{ items: Template[] }>("/extraction-templates", { signal: controller.signal }).then(
      response => setTemplates(response.items),
      () => { if (!controller.signal.aborted) setListError("无法读取模板目录，请检查管理员权限。"); },
    );
    api<{ items: Revision[] }>("/extraction-templates/revisions", { signal: controller.signal }).then(
      response => setRevisions(response.items),
      () => { if (!controller.signal.aborted) setError("无法读取草稿版本。"); },
    );
    return () => controller.abort();
  }, []);

  async function testTemplate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    const fields = new FormData(event.currentTarget);
    const templateId = String(fields.get("templateId") ?? "");
    const intent = ((event.nativeEvent as SubmitEvent).submitter as HTMLButtonElement | null)?.value;
    setPreview(undefined);
    setError("");
    setNotice("");
    let draft: unknown;
    try {
      if (intent !== "propose" && draftText.trim()) draft = JSON.parse(draftText);
    } catch {
      setError("自定义草稿必须是有效的 JSON。");
      return;
    }
    setBusy(true);
    try {
      if (intent === "propose") {
        const generated = await api<unknown>("/extraction-templates/propose", {
          method: "POST", body: JSON.stringify({ html: fields.get("html"), template_id: templateId || undefined }),
        });
        setDraftText(JSON.stringify(generated, null, 2));
        setSelectedRevision(undefined);
        setNotice("已生成草稿，可以编辑和测试。");
      } else if (intent === "save") {
        const template = draft as { template_id?: string } | undefined;
        const revision = await api<Revision>("/extraction-templates/revisions", {
          method: "POST",
          body: JSON.stringify({
            draft_json: draftText,
            expected_version: selectedRevision?.template_id === template?.template_id
              ? selectedRevision?.version ?? 0 : 0,
          }),
        });
        setSelectedRevision(revision);
        setRevisions(items => [revision, ...items]);
        setNotice(`已保存草稿版本 ${revision.version}。`);
      } else {
        setPreview(await api<Preview>("/extraction-templates/preview", {
          method: "POST",
          body: JSON.stringify({ html: fields.get("html"), template_id: draft ? undefined : templateId || undefined, draft }),
        }));
      }
    } catch (problem) {
      setError(problem instanceof Error ? problem.message : "解析失败。");
    } finally {
      setBusy(false);
    }
  }

  return <>
    <PageHeader title={t("采集模板", "Extraction templates")} summary={t("查看内置模板版本，用已获准使用的 HTML 测试提取。", "Browse template versions and test extraction on authorized HTML.")} />
    {listError && <p role="alert">{listError}</p>}
    {!templates && !listError && <p role="status">正在读取模板目录…</p>}
    {templates && <>
      <section className="panel" aria-label="内置模板">
        <h2>内置模板 · {templates.length}</h2>
        <ul className="detail-grid">
          {templates.map(item => <li key={item.id} className="py-2">
            <strong>{item.title}</strong>
            <p className="muted">{item.version} · {item.locales.join(" / ")}</p>
          </li>)}
        </ul>
      </section>
      <form className="panel mt-4 grid gap-4" onSubmit={testTemplate}>
        <h2>测试提取</h2>
        <label>模板<select name="templateId" className="field block w-full" defaultValue="">
          <option value="">自动选择或使用自定义草稿</option>
          {templates.map(item => <option key={item.id} value={item.id}>{item.title}</option>)}
        </select></label>
        <label>HTML<textarea name="html" className="field block w-full font-mono" rows={7} maxLength={200000} required /></label>
        <label>历史草稿<select className="field block w-full" value={selectedRevision
          ? selectedRevision.template_id + "/" + selectedRevision.version : ""} disabled={busy} onChange={async event => {
          const key = event.target.value;
          if (!key) {
            setSelectedRevision(undefined);
            setDraftText("");
            return;
          }
          setBusy(true);
          setError("");
          try {
            const loaded = await api<Revision & { draft: unknown }>("/extraction-templates/revisions/" + key);
            setDraftText(JSON.stringify(loaded.draft, null, 2));
            setSelectedRevision(loaded);
          } catch {
            setError("无法读取此草稿版本。");
          } finally {
            setBusy(false);
          }
        }}>
          <option value="">新草稿</option>
          {revisions.map(item => <option key={item.template_id + "/" + item.version}
            value={item.template_id + "/" + item.version}>{item.template_id} · v{item.version}{item.published_at ? " · 已发布" : ""}</option>)}
        </select></label>
        <label>自定义草稿 JSON<textarea className="field block w-full font-mono" rows={6} maxLength={50000}
          value={draftText} onChange={event => setDraftText(event.target.value)} /></label>
        <div className="flex flex-wrap gap-2">
          <Button type="submit" disabled={busy}>运行测试</Button>
          <Button type="submit" value="propose" variant="outline" disabled={busy}>将 HTML 发送至 DeepSeek 生成草稿</Button>
          <Button type="submit" value="save" formNoValidate variant="outline" disabled={busy || !draftText.trim()}>保存草稿版本</Button>
          <Button type="button" variant="outline" disabled={busy || !selectedRevision || !!selectedRevision.published_at}
            onClick={async () => {
              if (!selectedRevision || busy) return;
              setBusy(true);
              setError("");
              setNotice("");
              try {
                const key = encodeURIComponent(selectedRevision.template_id) + "/" + selectedRevision.version;
                const published = await api<Revision>("/extraction-templates/revisions/" + key + "/publish", { method: "POST" });
                setSelectedRevision(published);
                setRevisions(rows => rows.map(row => row.template_id !== published.template_id ? row
                  : row.version === published.version ? published : { ...row, published_at: null }));
                setNotice(`已发布保存的版本 ${published.version}。`);
              } catch {
                setError("发布失败，请重新读取草稿版本。");
              } finally {
                setBusy(false);
              }
            }}>发布所选版本</Button>
        </div>
        {busy && <p role="status">正在处理…</p>}
        {notice && <p role="status">{notice}</p>}
        {error && <p className="error" role="alert">{error}</p>}
      </form>
    </>}
    {preview && <section className="panel mt-4 min-w-0">
      <h2 role="status">{preview.template.title} · {preview.template.version}</h2>
      <pre className="whitespace-pre-wrap break-all">{JSON.stringify(preview, null, 2)}</pre>
    </section>}
  </>;
}
