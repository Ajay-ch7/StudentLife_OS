import type { Assignment, CalendarEvent, Exam, Task } from './api/client';

export type PlanKind = 'event' | 'study' | 'deadline' | 'exam';
export type Plan = { key: string; kind: PlanKind; title: string; at: Date; until?: Date; detail: string };

export function dayKey(date: Date) { return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`; }

export function collectPlans(events: CalendarEvent[], tasks: Task[], exams: Exam[], assignments: Assignment[]): Plan[] {
  return [
    ...events.map((item): Plan => ({ key: `event-${item.id}`, kind: item.event_type === 'study' ? 'study' : 'event', title: item.title, at: new Date(item.starts_at), until: new Date(item.ends_at), detail: item.location ?? '' })),
    ...exams.map((item): Plan => ({ key: `exam-${item.id}`, kind: 'exam', title: item.title, at: new Date(item.starts_at), detail: item.course_name })),
    ...tasks.filter((item) => item.deadline && item.status !== 'completed').map((item): Plan => ({ key: `task-${item.id}`, kind: 'deadline', title: item.title, at: new Date(item.deadline!), detail: `${item.priority} priority task` })),
    ...assignments.filter((item) => item.status === 'pending').map((item): Plan => ({ key: `assignment-${item.id}`, kind: 'deadline', title: item.title, at: new Date(item.due_at), detail: item.course_name })),
  ].sort((a, b) => a.at.getTime() - b.at.getTime());
}
