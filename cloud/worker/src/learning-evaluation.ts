export type LearningCycleEvaluation = {
  score: number;
  passed: boolean;
  checks: Array<{ id: string; passed: boolean; detail: string }>;
};

export function evaluateLearningCycle(input: {
  answer: string;
  searchCalls: number;
  searchResults: number;
  fetchedPages: number;
  repoFilesRead: string[];
  learningNotesSaved: number;
}): LearningCycleEvaluation {
  const answer = input.answer || "";
  const checks = [
    { id: "web_research", passed: input.searchResults > 0, detail: input.searchResults > 0 ? input.searchResults + " search result(s) were returned." : "Search was attempted but returned no usable results." },
    { id: "source_fetch", passed: input.fetchedPages > 0, detail: input.fetchedPages > 0 ? input.fetchedPages + " page(s) were successfully fetched." : "No page was successfully fetched." },
    { id: "repository_inspection", passed: input.repoFilesRead.length > 0, detail: input.repoFilesRead.length > 0 ? input.repoFilesRead.length + " repository file(s) were successfully read." : "No repository file was successfully read." },
    { id: "learning_persisted", passed: input.learningNotesSaved > 0, detail: input.learningNotesSaved > 0 ? input.learningNotesSaved + " new learning note(s) were saved." : "No new learning note was saved." },
    { id: "experiment_defined", passed: /\bexperiment\b/i.test(answer), detail: /\bexperiment\b/i.test(answer) ? "The report describes an experiment." : "The report does not describe an experiment." },
    { id: "measurable_criterion", passed: /success criterion|measurable|measure(?:ment)?/i.test(answer), detail: /success criterion|measurable|measure(?:ment)?/i.test(answer) ? "The report includes a measurable success criterion." : "The report lacks a measurable success criterion." }
  ];
  const score = Math.round(checks.filter(check => check.passed).length / checks.length * 100);
  return { score, passed: checks.every(check => check.passed), checks };
}

