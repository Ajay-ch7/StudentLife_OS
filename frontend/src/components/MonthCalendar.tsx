import { useState } from 'react';
import { dayKey, type Plan, type PlanKind } from '../plans';

const KIND_LABELS: Record<PlanKind, string> = { event: 'Event', study: 'Study', deadline: 'Deadline', exam: 'Exam' };
const time = new Intl.DateTimeFormat(undefined, { hour: 'numeric', minute: '2-digit' });

type Props = { plans: Plan[]; selected: Date; onSelect: (day: Date) => void };

export default function MonthCalendar({ plans, selected, onSelect }: Props) {
  const [month, setMonth] = useState(() => new Date(selected.getFullYear(), selected.getMonth(), 1));
  const byDay = new Map<string, Plan[]>();
  for (const plan of plans) byDay.set(dayKey(plan.at), [...(byDay.get(dayKey(plan.at)) ?? []), plan]);

  // Six Monday-first weeks always cover a month and keep the grid height steady.
  const lead = (month.getDay() + 6) % 7;
  const days = Array.from({ length: 42 }, (_, index) => new Date(month.getFullYear(), month.getMonth(), index - lead + 1));
  const move = (step: number) => setMonth(new Date(month.getFullYear(), month.getMonth() + step, 1));
  const goToToday = () => { const today = new Date(); setMonth(new Date(today.getFullYear(), today.getMonth(), 1)); onSelect(today); };
  const selectedPlans = byDay.get(dayKey(selected)) ?? [];

  return (
    <div className="month-layout">
      <div className="card month-card">
        <div className="month-bar">
          <h3 aria-live="polite">{month.toLocaleDateString(undefined, { month: 'long', year: 'numeric' })}</h3>
          <div>
            <button type="button" className="secondary-button" onClick={() => move(-1)} aria-label="Previous month">‹</button>
            <button type="button" className="secondary-button" onClick={goToToday}>Today</button>
            <button type="button" className="secondary-button" onClick={() => move(1)} aria-label="Next month">›</button>
          </div>
        </div>
        <div className="month-grid month-weekdays" aria-hidden="true">{days.slice(0, 7).map((day) => <span key={day.getDay()}>{day.toLocaleDateString(undefined, { weekday: 'short' })}</span>)}</div>
        <div className="month-grid">
          {days.map((day) => {
            const items = byDay.get(dayKey(day)) ?? [];
            const classes = ['day', day.getMonth() !== month.getMonth() && 'outside', dayKey(day) === dayKey(new Date()) && 'today', dayKey(day) === dayKey(selected) && 'selected'].filter(Boolean).join(' ');
            return (
              <button type="button" key={dayKey(day)} className={classes} aria-pressed={dayKey(day) === dayKey(selected)} aria-label={`${day.toLocaleDateString(undefined, { weekday: 'long', month: 'long', day: 'numeric' })}, ${items.length} plans`} onClick={() => onSelect(day)}>
                <span className="day-number">{day.getDate()}</span>
                {items.slice(0, 2).map((item) => <span key={item.key} className={`day-plan ${item.kind}`}>{item.title}</span>)}
                {items.length > 2 && <span className="day-more">+{items.length - 2} more</span>}
                <span className="day-dots">{items.slice(0, 4).map((item) => <i key={item.key} className={item.kind} />)}</span>
              </button>
            );
          })}
        </div>
        <div className="month-legend">{(Object.keys(KIND_LABELS) as PlanKind[]).map((kind) => <span key={kind}><i className={kind} />{KIND_LABELS[kind]}</span>)}</div>
      </div>
      <div className="card day-card" aria-live="polite">
        <h3>{selected.toLocaleDateString(undefined, { weekday: 'long', month: 'long', day: 'numeric' })}</h3>
        {selectedPlans.length ? <ol>{selectedPlans.map((plan) => (
          <li key={plan.key} className={plan.kind}>
            <time>{plan.kind === 'deadline' ? `Due ${time.format(plan.at)}` : plan.until ? `${time.format(plan.at)} - ${time.format(plan.until)}` : time.format(plan.at)}</time>
            <strong>{plan.title}</strong>
            <span className="muted">{[KIND_LABELS[plan.kind], plan.detail].filter(Boolean).join(' · ')}</span>
          </li>
        ))}</ol> : <p className="empty-state">Nothing planned. This day is free.</p>}
      </div>
    </div>
  );
}
