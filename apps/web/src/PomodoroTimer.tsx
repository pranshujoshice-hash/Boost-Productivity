import { useEffect, useMemo, useState } from "react";
import { pomodoroAction, Pomodoro, startPomodoro, Task } from "./api";

function format(seconds: number) { return `${Math.floor(seconds / 60).toString().padStart(2, "0")}:${(seconds % 60).toString().padStart(2, "0")}`; }

export function PomodoroTimer({ token, tasks, session, onChange }: { token: string; tasks: Task[]; session?: Pomodoro; onChange: (next?: Pomodoro) => void }) {
  const [taskId, setTaskId] = useState(""); const [minutes, setMinutes] = useState(25); const [, setTick] = useState(0);
  useEffect(() => { const interval = window.setInterval(() => setTick((value) => value + 1), 1000); return () => window.clearInterval(interval); }, []);
  const elapsed = useMemo(() => session?.status === "running" && session.started_at ? session.actual_seconds + Math.floor((Date.now() - new Date(session.started_at).getTime()) / 1000) : (session?.actual_seconds ?? 0), [session]);
  const remaining = Math.max(0, (session?.planned_seconds ?? minutes * 60) - elapsed);
  async function action(action: "pause" | "resume" | "complete" | "cancel") { if (!session) return; onChange(await pomodoroAction(token, session.id, action)); }
  async function start() { onChange(await startPomodoro(token, taskId || null, minutes * 60)); }
  return <section className="pomodoro card"><div><p className="eyebrow">FOCUS SESSION</p><h2>{format(remaining)}</h2><p>{session ? session.status : "Ready when you are"}</p></div>{session ? <div className="row"><button onClick={() => action(session.status === "running" ? "pause" : "resume")}>{session.status === "running" ? "Pause" : "Resume"}</button><button className="secondary" onClick={() => action("complete")}>Complete</button><button className="secondary" onClick={() => action("cancel")}>Cancel</button></div> : <div className="timer-setup"><select aria-label="Focus task" value={taskId} onChange={(event) => setTaskId(event.target.value)}><option value="">No linked task</option>{tasks.filter((task) => !task.archived_at && task.status !== "done").map((task) => <option key={task.id} value={task.id}>{task.title}</option>)}</select><input aria-label="Focus duration in minutes" type="number" min="1" max="240" value={minutes} onChange={(event) => setMinutes(Number(event.target.value))} /><button disabled={!token} onClick={start}>Start focus</button></div>}</section>;
}
