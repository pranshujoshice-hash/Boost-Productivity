import { DndContext, DragEndEvent, KeyboardSensor, PointerSensor, useDraggable, useDroppable, useSensor, useSensors } from "@dnd-kit/core";
import { CSS } from "@dnd-kit/utilities";
import { BoardColumn, Task } from "./api";

function Card({ task, onClick }: { task: Task; onClick: (task: Task) => void }) {
  const { attributes, listeners, setNodeRef, transform, isDragging } = useDraggable({ id: task.id });
  const labelColor = task.label_ids.map(id => task.label_colors?.[id]).find(Boolean);
  const isHigh = task.priority === "high" || task.priority === "urgent";
  return <article ref={setNodeRef} className={`kanban-card${isDragging ? " dragging" : ""}${isHigh ? " priority-high" : ""}`} style={{ transform: CSS.Translate.toString(transform), backgroundColor: labelColor ?? undefined }} {...listeners} {...attributes} onClick={() => !isDragging && onClick(task)}>
    <div className="card-title-row"><strong>{task.title}</strong>{isHigh && <span className="priority-flag" aria-label={`${task.priority} priority`}>!</span>}</div>
    <small>{task.priority}{task.due_at ? ` · due ${new Date(task.due_at).toLocaleDateString(undefined, { month: "short", day: "numeric" })}` : ""}</small>
    {labelColor && <span className="card-label">Label</span>}
  </article>;
}

function Column({ column, tasks, onTaskClick }: { column: BoardColumn; tasks: Task[]; onTaskClick: (task: Task) => void }) {
  const { setNodeRef, isOver } = useDroppable({ id: column.key });
  const exceedsWip = column.wip_limit !== null && tasks.length > column.wip_limit;
  return <section ref={setNodeRef} className={`kanban-column${isOver ? " over" : ""}`} aria-label={`${column.name} column`}><header><h3>{column.name}</h3><span className={exceedsWip ? "wip-warning" : ""}>{tasks.length}{column.wip_limit !== null ? ` / ${column.wip_limit}` : ""}</span></header>{tasks.map(task => <Card key={task.id} task={task} onClick={onTaskClick} />)}{tasks.length === 0 && <p className="drop-hint">Drop a task here</p>}</section>;
}

export function Kanban({ columns, tasks, onMove, onTaskClick }: { columns: BoardColumn[]; tasks: Task[]; onMove: (taskId: string, status: string, position: number) => void; onTaskClick: (task: Task) => void }) {
  const sensors = useSensors(useSensor(PointerSensor, { activationConstraint: { distance: 6 } }), useSensor(KeyboardSensor));
  function handleDragEnd(event: DragEndEvent) { if (event.over) onMove(String(event.active.id), String(event.over.id), tasks.filter(task => task.status === event.over?.id).length); }
  return <DndContext sensors={sensors} onDragEnd={handleDragEnd}><div className="kanban-board">{columns.map(column => <Column key={column.id} column={column} tasks={tasks.filter(task => task.status === column.key && !task.archived_at)} onTaskClick={onTaskClick} />)}</div></DndContext>;
}
