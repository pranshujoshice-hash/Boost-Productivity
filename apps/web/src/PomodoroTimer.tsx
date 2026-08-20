import { useEffect, useMemo, useRef, useState } from "react";
import { pomodoroAction, Pomodoro, startPomodoro, Task } from "./api";

export function remainingSeconds(session: Pomodoro | undefined, minutes: number, now: number): number {
  if (!session) return minutes * 60;
  const elapsed = session.status === "running" && session.started_at ? session.actual_seconds + Math.floor((now - new Date(session.started_at).getTime()) / 1000) : session.actual_seconds;
  return Math.max(0, session.planned_seconds - elapsed);
}
function format(seconds: number) { return `${Math.floor(seconds / 60).toString().padStart(2, "0")}:${(seconds % 60).toString().padStart(2, "0")}`; }

export function PomodoroTimer({ token, tasks, session, onChange }: { token: string; tasks: Task[]; session?: Pomodoro; onChange: (next?: Pomodoro) => void }) {
  const [taskId, setTaskId] = useState(""), [minutes, setMinutes] = useState(25), [now, setNow] = useState(() => Date.now()), [notifyMe, setNotifyMe] = useState(false);
  const notifiedSession = useRef<string>();
  useEffect(() => { if (session?.status !== "running") return; setNow(Date.now()); const interval = window.setInterval(() => setNow(Date.now()), 1000); return () => window.clearInterval(interval); }, [session?.id, session?.status]);
  const remaining = useMemo(() => remainingSeconds(session, minutes, now), [session, minutes, now]);
  useEffect(() => { notifiedSession.current = undefined; }, [session?.id]);
  useEffect(() => {
    if (!notifyMe || !session || remaining > 0 || notifiedSession.current === session.id) return;
    notifiedSession.current = session.id;
    const context = new AudioContext(); const oscillator = context.createOscillator(); const gain = context.createGain();
    oscillator.frequency.value = 880; gain.gain.setValueAtTime(0.12, context.currentTime); oscillator.connect(gain).connect(context.destination); oscillator.start(); oscillator.stop(context.currentTime + 0.32);
    window.setTimeout(() => context.close(), 450);
  }, [notifyMe, session, remaining]);
  async function enableNotifications() { setNotifyMe(true); if ("Notification" in window && Notification.permission === "default") await Notification.requestPermission(); }
  async function action(action: "pause" | "resume" | "complete" | "cancel") { if (session) onChange(await pomodoroAction(token, session.id, action)); }
  async function start() { onChange(await startPomodoro(token, taskId || null, minutes * 60)); }
  return <section className="pomodoro"><div><p className="eyebrow">FOCUS SESSION</p><h2 aria-live="polite">{format(remaining)}</h2><p className="metadata">{session ? session.status : "Ready when you are"}{session && remaining === 0 ? " · time is up" : ""}</p></div><div className="pomodoro-actions"><button className={`notify-button${notifyMe ? " enabled" : ""}`} onClick={enableNotifications}>{notifyMe ? "✓ Notifications enabled" : "Notify me"}</button>{session ? <div className="row"><button className="primary" onClick={() => action(session.status === "running" ? "pause" : "resume")}>{session.status === "running" ? "Pause" : "Resume"}</button><button className="secondary" onClick={() => action("complete")}>Complete</button><button className="secondary" onClick={() => action("cancel")}>Cancel</button></div> : <div className="timer-setup"><select aria-label="Focus task" value={taskId} onChange={e => setTaskId(e.target.value)}><option value="">No linked task</option>{tasks.filter(t => !t.archived_at && t.status !== "done").map(t => <option key={t.id} value={t.id}>{t.title}</option>)}</select><input aria-label="Focus duration in minutes" type="number" min="1" max="240" value={minutes} onChange={e => setMinutes(Math.max(1, Number(e.target.value)))} /><button className="primary" disabled={!token} onClick={start}>Start focus</button></div>}</div></section>;
}
