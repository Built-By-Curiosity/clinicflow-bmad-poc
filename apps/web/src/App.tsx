import { useEffect, useState } from 'react';
import { getHealth } from './api/client';

type ApiState = 'checking' | 'ok' | 'unreachable';

export function App() {
  const [api, setApi] = useState<ApiState>('checking');

  useEffect(() => {
    getHealth()
      .then((h) => setApi(h.status === 'ok' ? 'ok' : 'unreachable'))
      .catch(() => setApi('unreachable'));
  }, []);

  return (
    <main style={{ fontFamily: 'system-ui, sans-serif', padding: '2rem' }}>
      <h1>ClinicFlow</h1>
      <p>
        API status: <strong data-testid="api-status">{api}</strong>
      </p>
    </main>
  );
}
