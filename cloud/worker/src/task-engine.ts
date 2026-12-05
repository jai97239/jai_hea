export type TaskPlanStep = { title: string; objective: string };

export function parseTaskPlan(raw: string): TaskPlanStep[] {
  const candidates = [raw.match(/```(?:json)?\s*([\s\S]*?)\s*```/)?.[1], raw.match(/\{[\s\S]*\}/)?.[0], raw.trim()].filter(Boolean) as string[];
  for (const candidate of candidates) {
    try {
      const parsed = JSON.parse(candidate);
      const rows = Array.isArray(parsed) ? parsed : parsed.steps;
      if (!Array.isArray(rows) || rows.length < 1 || rows.length > 4) continue;
      const steps = rows.map((row: any) => ({
        title: typeof row?.title === "string" ? row.title.trim().slice(0, 120) : "",
        objective: typeof row?.objective === "string" ? row.objective.trim().slice(0, 1800) : ""
      }));
      if (steps.every((step: TaskPlanStep) => step.title.length > 0 && step.objective.length >= 20)) return steps;
    } catch { /* try the next representation */ }
  }
  throw new Error("ATLAS could not produce a valid bounded work plan. No execution steps were started.");
}
