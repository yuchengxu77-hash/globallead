export type DemoRow = { id: string; title: string; description: string; status: string; details: [string, string][] };

export const activity = [
  ["企业档案已更新", "今天 10:20"],
  ["开发信草稿等待审批", "今天 09:45"],
  ["联系人资料已录入", "昨天 16:30"],
];

export const contacts: DemoRow[] = [
  { id: "c1", title: "示例联系人 A", description: "采购部", status: "待验证",
    details: [["部门", "采购部"], ["邮箱", "buyer@example.invalid"], ["来源", "界面演示"]] },
  { id: "c2", title: "示例联系人 B", description: "渠道合作部", status: "待验证",
    details: [["部门", "渠道合作部"], ["邮箱", "partner@example.invalid"], ["来源", "界面演示"]] },
];

export const drafts: DemoRow[] = [
  { id: "e1", title: "产品资料介绍", description: "渠道合作询问", status: "待审批",
    details: [["主题", "产品资料与渠道合作"], ["审批状态", "待审批"],
      ["正文", "您好，想了解贵团队近期的品类采购计划。如有需要，我们可以提供产品规格与样品信息。"]] },
  { id: "e2", title: "样品需求跟进", description: "样品沟通", status: "草稿",
    details: [["主题", "确认样品规格"], ["审批状态", "草稿"], ["正文", "您好，请问您希望了解哪些样品规格？"]] },
];

export type TaskStatus = "queued" | "running" | "completed" | "failed";
const taskLabels: Record<TaskStatus, string> = {
  queued: "排队中", running: "处理中", completed: "已完成", failed: "失败",
};

const sampleTasks: { id: string; title: string; status: TaskStatus }[] = [
  { id: "t1", title: "企业资料整理", status: "queued" },
  { id: "t2", title: "档案完整性检查", status: "running" },
  { id: "t3", title: "企业档案导入", status: "completed" },
  { id: "t4", title: "资料状态检查", status: "failed" },
];

export const tasks: DemoRow[] = sampleTasks.map(({ id, title, status }) => ({
  id, title, description: "演示任务", status: taskLabels[status],
  details: [["任务状态", taskLabels[status]], ["任务来源", "界面演示"]],
}));

export const pendingTaskCount = sampleTasks.filter(task => task.status === "queued" || task.status === "running").length;
