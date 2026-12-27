import { FormEvent, useState } from 'react';
import { api, type Assignment, type CalendarEvent, type Exam, type Task } from '../api/client';
import MonthCalendar from '../components/MonthCalendar';
import { collectPlans, dayKey } from '../plans';

type Props = { events: CalendarEvent[]; tasks: Task[]; exams: Exam[]; assignments: Assignment[]; onChanged: () => void };
const emptyForm = { title: '', starts_at: '', ends_at: '', event_type: 'event', location: '' };

function toPayload(form: typeof emptyForm) {
  return { title: form.title, description: null, starts_at: new Date(form.starts_at).toISOString(), ends_at: new Date(form.ends_at).toISOString(), event_type: form.event_type, location: form.location || null, task_id: null };
}

export default function CalendarPage({ events, tasks, exams, assignments, onChanged }: Props) {
  const [selected, setSelected] = useState(() => new Date());
  const [form, setForm] = useState(emptyForm);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  function selectDay(day: Date) {
    setSelected(day);
    // Prefill the form with the chosen day, keeping any times already typed.
    setForm((current) => ({ ...current, starts_at: `${dayKey(day)}T${current.starts_at.slice(11) || '17:00'}`, ends_at: `${dayKey(day)}T${current.ends_at.slice(11) || '18:00'}` }));
  }

  async function addEvent(event: FormEvent) {
    event.preventDefault(); setError(null); setNotice(null);
    try {
      const payload = toPayload(form);
      if (form.event_type === 'interview') {
        // Interviews outrank study blocks, so the orchestrator plans around clashes instead of refusing.
        const result = await api.planAroundEvent(payload);
        if (result.status === 'fallback') { setError(result.fallback_reason ?? 'Unable to plan this interview.'); return; }
        setNotice(result.status === 'pending_approval' ? 'Your interview plan is ready. Review it under Approvals to update your calendar.' : 'Interview scheduled.');
        await onChanged(); setForm(emptyForm); return;
      }
      const conflict = await api.checkCalendarConflicts(payload);
      if (conflict.has_conflict) { setError(conflict.reasons.join('; ')); return; }
      await api.createCalendarEvent(payload); await onChanged(); setForm(emptyForm);
    } catch (requestError) { setError(requestError instanceof Error ? requestError.message : 'Unable to schedule event.'); }
  }

  return <section className="calendar-page"><div className="section-heading"><div><p className="eyebrow">Deterministic scheduling</p><h2>Calendar</h2></div><span className="muted">Pick a date to see its plans</span></div>
    <MonthCalendar plans={collectPlans(events, tasks, exams, assignments)} selected={selected} onSelect={selectDay} />
    <h3 className="add-event">Add an event</h3>
    {error && <div className="notice error" role="alert">{error}</div>}
    {notice && <div className="notice" role="status">{notice}</div>}
    <form className="task-form calendar-form" onSubmit={addEvent}><label className="wide">Event title<input required value={form.title} onChange={(event) => setForm({ ...form, title: event.target.value })} placeholder="e.g. Algorithms lecture" /></label><label>Starts<input required type="datetime-local" value={form.starts_at} onChange={(event) => setForm({ ...form, starts_at: event.target.value })} /></label><label>Ends<input required type="datetime-local" value={form.ends_at} onChange={(event) => setForm({ ...form, ends_at: event.target.value })} /></label><label>Type<select value={form.event_type} onChange={(event) => setForm({ ...form, event_type: event.target.value })}><option value="event">Event</option><option value="class">Class</option><option value="study">Study</option><option value="interview">Interview (move clashing study blocks)</option></select></label><label>Location<input value={form.location} onChange={(event) => setForm({ ...form, location: event.target.value })} /></label><button className="primary-button" type="submit">Schedule</button></form>
  </section>;
}
