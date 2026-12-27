import { useCallback, useEffect, useState } from 'react';
import { api, type TelegramStatus } from '../api/client';

export default function TelegramCard() {
  const [status, setStatus] = useState<TelegramStatus | null>(null);
  const [link, setLink] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(() => {
    api.getTelegramStatus().then((next) => {
      setStatus(next);
      if (next.connected) setLink(null);
    }).catch(() => setStatus(null));
  }, []);

  useEffect(refresh, [refresh]);

  // While a link is open, watch for the student pressing Start in Telegram.
  useEffect(() => {
    if (!link) return;
    const timer = setInterval(refresh, 3000);
    return () => clearInterval(timer);
  }, [link, refresh]);

  async function run(action: () => Promise<void>) {
    setError(null);
    try { await action(); } catch (requestError) { setError(requestError instanceof Error ? requestError.message : 'Something went wrong.'); }
  }

  if (!status?.available) return null;
  return (
    <div className="card telegram-card">
      <h2>Telegram alerts</h2>
      {status.connected ? (
        <>
          <p className="muted">Connected. New tasks, schedule clashes and plans waiting for approval are sent to your chat.</p>
          <button className="secondary-button" onClick={() => run(async () => { await api.disconnectTelegram(); refresh(); })}>Disconnect</button>
        </>
      ) : link ? (
        <>
          <p className="muted">Open the bot and press <strong>Start</strong>. This page updates by itself.</p>
          <a className="primary-button" href={link} target="_blank" rel="noreferrer">Open Telegram</a>
        </>
      ) : (
        <>
          <p className="muted">Get alerts in your own Telegram chat, and approve plans from there.</p>
          <button className="primary-button" onClick={() => run(async () => setLink((await api.createTelegramLink()).url))}>Connect Telegram</button>
        </>
      )}
      {error && <div className="notice error" role="alert">{error}</div>}
    </div>
  );
}
