"use client";
import { Card, CardHeader } from "@/components/ui/Card";
import { Load, PageTitle } from "@/components/ui/Kit";
import { TaskBoard, TaskForm } from "@/components/domain/Tasks";
import { useRole } from "@/lib/auth";
import { useTx } from "@/lib/labels";
import type { Task } from "@/lib/shapes";
import type { Page } from "@/lib/types";
import { useApi } from "@/lib/useApi";

export default function TasksPage() {
  const tx = useTx();
  const role = useRole();
  const tasks = useApi<Page<Task>>("/tasks?page_size=200");
  return (
    <>
      <PageTitle
        title={role === "AGENT_AFI" ? tx("Mes tâches", "مهامي") : tx("Tâches", "المهام")}
        subtitle={tx("Assignées par la Direction générale", "مسندة من الإدارة العامة")}
      />
      {role === "ADMIN_DG" && (
        <Card className="mb-4">
          <CardHeader title={tx("Nouvelle tâche", "مهمة جديدة")} />
          <TaskForm onCreated={tasks.reload} />
        </Card>
      )}
      <Card>
        <Load {...tasks}>{(p) => <TaskBoard tasks={p.items} onChange={tasks.reload} />}</Load>
      </Card>
    </>
  );
}
