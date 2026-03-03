export const DASHBOARD_REFRESH_EVENT = 'medrec:dashboard-refresh';
export const DASHBOARD_REFRESH_STORAGE_KEY = 'medrec:dashboard-refresh-ts';

export const emitDashboardRefresh = (source = 'unknown') => {
  const timestamp = Date.now();
  const nonce = Math.random().toString(36).slice(2, 8);
  const payload = { source, timestamp, nonce };

  if (typeof window !== 'undefined') {
    window.dispatchEvent(
      new CustomEvent(DASHBOARD_REFRESH_EVENT, {
        detail: payload,
      })
    );
  }

  if (typeof localStorage !== 'undefined') {
    localStorage.setItem(DASHBOARD_REFRESH_STORAGE_KEY, JSON.stringify(payload));
  }
};

export const subscribeDashboardRefresh = (handler) => {
  if (typeof window === 'undefined') {
    return () => {};
  }

  const onCustomRefresh = (event) => {
    handler(event?.detail);
  };

  const onStorageRefresh = (event) => {
    if (event.key === DASHBOARD_REFRESH_STORAGE_KEY) {
      try {
        const parsed = event.newValue ? JSON.parse(event.newValue) : null;
        if (parsed && typeof parsed === 'object') {
          handler({
            source: parsed.source || 'storage',
            timestamp: Number(parsed.timestamp) || Date.now(),
            nonce: parsed.nonce,
          });
          return;
        }
      } catch {
        // Backward compatibility with old numeric format
      }

      handler({ source: 'storage', timestamp: Number(event.newValue) || Date.now() });
    }
  };

  window.addEventListener(DASHBOARD_REFRESH_EVENT, onCustomRefresh);
  window.addEventListener('storage', onStorageRefresh);

  return () => {
    window.removeEventListener(DASHBOARD_REFRESH_EVENT, onCustomRefresh);
    window.removeEventListener('storage', onStorageRefresh);
  };
};
