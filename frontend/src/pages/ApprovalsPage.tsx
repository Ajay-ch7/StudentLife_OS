import { useState } from 'react';
import { api, type Approval } from '../api/client';

const ACTION_LABELS: Record<string, string> = { reschedule_event: 'Reschedule event', send_email_draft: 'Send email', orchestrated_plan: 'Multi-agent plan', submit_application: 'Submit application', reschedule_missed_sessions: 'Reschedule study sessions' };

/** The server records what happened after approval, including failures. */
function failure(item: Approval): string | null {
  if (!item.result_json) return null;
  try {
    const result = JSON.parse(item.result_json);
    if (result.status === 'error') return result.error ?? 'The action failed.';
    const failed = (result.results ?? []).filter((step: { status: string }) => step.status === 'error');
    return failed.length ? failed.map((step: { action: string; error?: string }) => `${step.action}: ${step.error ?? 'failed'}`).join('; ') : null;
  } catch {
    return null;
  }
}

export default function ApprovalsPage({ approvals, onChanged }: { approvals: Approval[]; onChanged: () => void }) {
  const [error, setError] = useState<string | null>(null);
  async function resolve(id: number, action: 'approve' | 'reject') {
    setError(null);
    try {
      const item = action === 'approve' ? await api.approve(id) : await api.reject(id);
      const problem = failure(item);
      if (problem) setError(`Approved, but the action failed: ${problem}`);
      await onChanged();
    }
    catch (requestError) { setError(requestError instanceof Error ? requestError.message : 'Unable to update approval.'); }
  }
  return <section><div className="section-heading"><div><p className="eyebrow">Human control</p><h2>Approvals</h2></div><span className="muted">{approvals.filter((item) => item.status === 'pending').length} pending</span></div>{error && <div className="notice error">{error}</div>}<div className="task-list">{approvals.length ? approvals.map((item) => <article className="task-row" key={item.id}><div><strong>{ACTION_LABELS[item.action_type] ?? item.action_type}</strong><p className="muted approval-text">{item.description}</p></div>{item.status === 'pending' ? <div style={{ display: 'flex', gap: 8 }}><button className="primary-button" onClick={() => resolve(item.id, 'approve')}>Approve</button><button className="secondary-button" onClick={() => resolve(item.id, 'reject')}>Reject</button></div> : <span className="task-status">{item.status}</span>}</article>) : <p className="empty-state">Nothing waiting for approval.</p>}</div></section>;
}
