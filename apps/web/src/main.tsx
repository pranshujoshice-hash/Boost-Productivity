import { FormEvent, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  archiveTask,
  BoardColumn,
  createLabel,
  createTask,
  getBoard,
  getLabels,
  getProjects,
  getTasks,
  Label,
  login,
  moveTask,
  Project,
  restoreTask,
  Task,
  updateTask,
} from "./api";
import { Kanban } from "./Kanban";
import "./styles.css";

type Session = { accessToken: string; email: string };
type Page = "home" | "board" | "archive";
const statuses = ["backlog", "todo", "in_progress", "blocked", "done"],
  priorities = ["low", "medium", "high", "urgent"];
type Draft = {
  title: string;
  description: string;
  status: string;
  priority: string;
  due_at: string;
  estimate_minutes: string;
  project_id: string;
  label_ids: string[];
};
const blank = (): Draft => ({
  title: "",
  description: "",
  status: "todo",
  priority: "medium",
  due_at: "",
  estimate_minutes: "",
  project_id: "",
  label_ids: [],
});

function Auth({ done }: { done: (s: Session) => void }) {
  const [email, setEmail] = useState(""),
    [password, setPassword] = useState("");
  return (
    <main className="auth-page">
      <section className="auth-card">
        <h1>Focus Flow</h1>
        <form
          className="auth-fields"
          onSubmit={async (e) => {
            e.preventDefault();
            const token = await login(email, password);
            done({ accessToken: token.access_token, email });
          }}
        >
          <input
            type="email"
            required
            placeholder="Email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
          <input
            type="password"
            required
            placeholder="Password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
          <button>Log in</button>
        </form>
      </section>
    </main>
  );
}

function TaskDialog({
  task,
  token,
  projects,
  labels,
  onSaved,
  onClose,
}: {
  task?: Task;
  token: string;
  projects: Project[];
  labels: Label[];
  onSaved: (task: Task) => void;
  onClose: () => void;
}) {
  const [d, setD] = useState<Draft>(blank());
  useEffect(
    () =>
      setD(
        task
          ? {
              title: task.title,
              description: task.description ?? "",
              status: task.status,
              priority: task.priority,
              due_at: task.due_at?.slice(0, 16) ?? "",
              estimate_minutes: task.estimate_minutes?.toString() ?? "",
              project_id: task.project_id ?? "",
              label_ids: task.label_ids,
            }
          : blank()
      ),
    [task]
  );
  async function save(e: FormEvent) {
    e.preventDefault();
    const data = {
      title: d.title,
      description: d.description || null,
      status: d.status,
      priority: d.priority,
      due_at: d.due_at ? new Date(d.due_at).toISOString() : null,
      estimate_minutes: d.estimate_minutes ? Number(d.estimate_minutes) : null,
      project_id: d.project_id || null,
      label_ids: d.label_ids,
    };
    const saved = task
      ? await updateTask(token, task.id, data)
      : await createTask(token, data.title, data.description, data);
    onSaved(saved);
    onClose();
  }
  async function toggleArchive() {
    if (!task) return;
    const saved = task.archived_at
      ? await restoreTask(token, task.id)
      : (await archiveTask(token, task.id),
        { ...task, archived_at: new Date().toISOString() });
    onSaved(saved);
    onClose();
  }
  return (
    <div className="modal-backdrop">
      <form className="task-modal" onSubmit={save}>
        <div className="section-heading">
          <h2>{task ? "Task details" : "New task"}</h2>
          <button type="button" className="secondary" onClick={onClose}>
            Close
          </button>
        </div>
        <label>
          Title
          <input
            required
            value={d.title}
            onChange={(e) => setD({ ...d, title: e.target.value })}
          />
        </label>
        <label>
          Description
          <textarea
            value={d.description}
            onChange={(e) => setD({ ...d, description: e.target.value })}
          />
        </label>
        <div className="detail-grid">
          <label>
            Status
            <select
              value={d.status}
              onChange={(e) => setD({ ...d, status: e.target.value })}
            >
              {statuses.map((x) => (
                <option key={x} value={x}>
                  {x}
                </option>
              ))}
            </select>
          </label>
          <label>
            Priority
            <select
              value={d.priority}
              onChange={(e) => setD({ ...d, priority: e.target.value })}
            >
              {priorities.map((x) => (
                <option key={x} value={x}>
                  {x}
                </option>
              ))}
            </select>
          </label>
          <label>
            Due at
            <input
              type="datetime-local"
              value={d.due_at}
              onChange={(e) => setD({ ...d, due_at: e.target.value })}
            />
          </label>
          <label>
            Estimate minutes
            <input
              type="number"
              min="1"
              value={d.estimate_minutes}
              onChange={(e) => setD({ ...d, estimate_minutes: e.target.value })}
            />
          </label>
          <label>
            Project
            <select
              value={d.project_id}
              onChange={(e) => setD({ ...d, project_id: e.target.value })}
            >
              <option value="">No project</option>
              {projects.map((x) => (
                <option key={x.id} value={x.id}>
                  {x.name}
                </option>
              ))}
            </select>
          </label>
        </div>
        <fieldset>
          <legend>Labels</legend>
          {labels.map((x) => (
            <label className="check" key={x.id}>
              <input
                type="checkbox"
                checked={d.label_ids.includes(x.id)}
                onChange={() =>
                  setD({
                    ...d,
                    label_ids: d.label_ids.includes(x.id)
                      ? d.label_ids.filter((id) => id !== x.id)
                      : [...d.label_ids, x.id],
                  })
                }
              />
              <span
                className="label-dot"
                style={{ background: x.color ?? "#64748b" }}
              />
              {x.name}
            </label>
          ))}
        </fieldset>
        {task && (
          <p className="metadata">
            Created: {new Date(task.created_at).toLocaleString()}
            <br />
            Archived:{" "}
            {task.archived_at
              ? new Date(task.archived_at).toLocaleString()
              : "No"}
          </p>
        )}
        <button>Save</button>
        {task && (
          <button type="button" className="secondary" onClick={toggleArchive}>
            {task.archived_at ? "Restore" : "Archive"}
          </button>
        )}
      </form>
    </div>
  );
}

function Home({ session }: { session: Session }) {
  const [tasks, setTasks] = useState<Task[]>([]),
    [columns, setColumns] = useState<BoardColumn[]>([]),
    [projects, setProjects] = useState<Project[]>([]),
    [labels, setLabels] = useState<Label[]>([]),
    [page, setPage] = useState<Page>("home"),
    [dialog, setDialog] = useState<Task | null | undefined>();
  async function load(archived = page === "archive") {
    const [t, c, p, l] = await Promise.all([
      getTasks(session.accessToken, { includeArchived: archived }),
      getBoard(session.accessToken),
      getProjects(session.accessToken),
      getLabels(session.accessToken),
    ]);
    setTasks(t);
    setColumns(c);
    setProjects(p);
    setLabels(l);
  }
  const visible = tasks.filter((t) =>
    page === "archive" ? !!t.archived_at : !t.archived_at
  );
  return (
    <main>
      <header className="app-header">
        <h1>Focus Flow</h1>
      </header>
      <nav className="app-nav">
        {(["home", "board", "archive"] as Page[]).map((x) => (
          <button
            key={x}
            className={page === x ? "active" : "secondary"}
            onClick={() => {
              setPage(x);
              void load(x === "archive");
            }}
          >
            {x}
          </button>
        ))}
      </nav>
      <div className="section-heading">
        <h2>
          {page === "archive"
            ? "Archived tasks"
            : page === "board"
            ? "Kanban board"
            : "Tasks"}
        </h2>
        <div className="row">
          <button className="secondary" onClick={() => void load()}>
            Refresh
          </button>
          {page === "home" && (
            <button onClick={() => setDialog(null)}>New task</button>
          )}
        </div>
      </div>
      {page === "board" ? (
        <Kanban
          columns={columns}
          tasks={visible}
          onMove={async (id, status, position) => {
            await moveTask(session.accessToken, id, status, position);
            await load();
          }}
          onTaskClick={setDialog}
        />
      ) : (
        <ul>
          {visible.map((task) => (
            <li
              className="task-row"
              key={task.id}
              onClick={() => setDialog(task)}
            >
              <span>
                <strong>{task.title}</strong>
                <small>{task.description || "No description"}</small>
              </span>
            </li>
          ))}
        </ul>
      )}
      <form
        className="label-create"
        onSubmit={async (e) => {
          e.preventDefault();
          const f = e.currentTarget;
          const name = (f.elements.namedItem("name") as HTMLInputElement).value,
            color = (f.elements.namedItem("color") as HTMLInputElement).value;
          setLabels([
            ...labels,
            await createLabel(session.accessToken, name, color),
          ]);
          f.reset();
        }}
      >
        <input name="name" required placeholder="New label" />
        <input name="color" type="color" defaultValue="#38bdf8" />
        <button>Create label</button>
      </form>
      {dialog !== undefined && (
        <TaskDialog
          task={dialog ?? undefined}
          token={session.accessToken}
          projects={projects}
          labels={labels}
          onSaved={(task) =>
            setTasks((all) =>
              all.some((x) => x.id === task.id)
                ? all.map((x) => (x.id === task.id ? task : x))
                : [task, ...all]
            )
          }
          onClose={() => setDialog(undefined)}
        />
      )}
    </main>
  );
}
function App() {
  const [s, setS] = useState<Session>();
  return s ? <Home session={s} /> : <Auth done={setS} />;
}
createRoot(document.getElementById("root")!).render(<App />);
