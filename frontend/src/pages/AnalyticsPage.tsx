// Analytics: compact charts built only from existing endpoints.
import { BarList } from "../charts/BarList";
import { Donut, type DonutSegment } from "../charts/Donut";
import { DifficultyBadge } from "../components/ui/Badges";
import { Card } from "../components/ui/Card";
import { Async } from "../components/ui/States";
import { useApi } from "../hooks/useApi";
import { formatNumber, formatPercent } from "../utils/format";

// Statuses shown individually; anything else (e.g. "Restrictions Failed") is grouped as Other.
const OUTCOMES = [
  { status: "Accepted", tone: "accent" },
  { status: "Wrong Answer", tone: "danger" },
  { status: "Time Limit Exceeded", tone: "warning" },
  { status: "Runtime Error", tone: "accent-2" },
  { status: "Memory Limit Exceeded", tone: "medium" },
  { status: "Compile Error", tone: "muted" },
] as const;

export function AnalyticsPage() {
  const summary = useApi("summary", (api) => api.summary());
  const difficulty = useApi("difficulty", (api) => api.difficultyProgress());
  const topics = useApi("topics", (api) => api.topicProgress());
  // There is no aggregate endpoint; one tiny request per status reads each total.
  const outcomes = useApi("submission-outcomes", (api) =>
    Promise.all(OUTCOMES.map(({ status }) => api.submissions({ status, limit: 1 }).then((page) => page.total))),
  );

  return (
    <div className="lt-page lt-grid">
      <Card title="Attempted questions" subtitle="Questions with at least one submission">
        <Async state={summary} loadingRows={4}>
          {(s) => (
            <Donut
              centerValue={formatPercent(s.solved_questions, s.attempted_questions, 0)}
              centerLabel="solved"
              segments={[
                { label: "Solved", value: s.solved_questions, tone: "accent" },
                { label: "Not solved yet", value: s.attempted_unsolved_questions, tone: "warning" },
              ]}
            />
          )}
        </Async>
      </Card>

      <Card title="Submission outcomes" subtitle="Every attempt, including repeated ones">
        <Async state={summary} loadingRows={6}>
          {(s) => (
            <Async state={outcomes} loadingRows={6}>
              {(counts) => {
                const other = s.total_submissions - counts.reduce((sum, count) => sum + count, 0);
                const rows: { label: string; value: number; tone: DonutSegment["tone"] }[] = OUTCOMES.map(
                  ({ status, tone }, index) => ({ label: status, value: counts[index], tone }),
                );
                if (other > 0) rows.push({ label: "Other", value: other, tone: "muted" });
                const max = Math.max(1, ...rows.map((row) => row.value));
                return (
                  <BarList
                    labelWidth={150}
                    rows={rows.map((row) => ({
                      key: row.label,
                      label: row.label,
                      segments: [{ value: row.value, tone: row.tone }],
                      max,
                      annotation: (
                        <>
                          <strong>{formatNumber(row.value)}</strong>
                          <span className="lt-muted"> · {formatPercent(row.value, s.total_submissions)}</span>
                        </>
                      ),
                    }))}
                  />
                );
              }}
            </Async>
          )}
        </Async>
      </Card>

      <Card title="By difficulty" className="lt-grid__wide">
        <Async state={difficulty} loadingRows={3}>
          {(rows) => (
            <table className="lt-table">
              <thead>
                <tr>
                  <th scope="col">Difficulty</th>
                  <th scope="col">Solved</th>
                  <th scope="col">Attempted</th>
                  <th scope="col">Not solved yet</th>
                  <th scope="col">In catalogue</th>
                  <th scope="col">Catalogue solved</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((row) => (
                  <tr key={row.difficulty}>
                    <th scope="row">
                      <DifficultyBadge difficulty={row.difficulty} />
                    </th>
                    <td>{formatNumber(row.solved)}</td>
                    <td>{formatNumber(row.attempted)}</td>
                    <td>{formatNumber(row.attempted_unsolved)}</td>
                    <td>{formatNumber(row.total_questions)}</td>
                    <td>{row.solved_percentage}%</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </Async>
      </Card>

      <Card title="Most practised topics" subtitle="Top 10 by attempted questions" className="lt-grid__wide">
        <Async state={topics} loadingRows={6}>
          {(rows) => {
            const top = [...rows]
              .filter((row) => row.attempted > 0)
              .sort((a, b) => b.attempted - a.attempted || a.name.localeCompare(b.name))
              .slice(0, 10);
            const max = Math.max(1, ...top.map((row) => row.attempted));
            return (
              <BarList
                labelWidth={150}
                rows={top.map((row) => ({
                  key: row.slug,
                  label: row.name,
                  segments: [
                    { value: row.solved, tone: "accent", title: `${row.solved} solved` },
                    { value: row.attempted_unsolved, tone: "warning", title: `${row.attempted_unsolved} not solved yet` },
                  ],
                  max,
                  annotation: (
                    <>
                      <strong>{formatNumber(row.solved)}</strong> / {formatNumber(row.attempted)} solved
                    </>
                  ),
                }))}
              />
            );
          }}
        </Async>
      </Card>
    </div>
  );
}
