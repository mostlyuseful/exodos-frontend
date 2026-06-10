import { useState, useEffect, useRef } from 'react';

const POLL_INTERVAL = 5000; // 5 seconds
const STABLE_POLLS = 3;     // stop after 3 stable polls

export function useCoverVersion() {
  const [version, setVersion] = useState(0);
  const lastCount = useRef<number | null>(null);
  const stableCount = useRef(0);
  const mounted = useRef(true);

  useEffect(() => {
    mounted.current = true;
    let timer: ReturnType<typeof setInterval>;

    const poll = async () => {
      try {
        const res = await fetch('/api/admin/status');
        if (!res.ok) return;
        const data = await res.json();
        const count = data.covers as number;

        if (lastCount.current !== null && count > lastCount.current) {
          if (mounted.current) setVersion((v) => v + 1);
          stableCount.current = 0;
        } else if (lastCount.current === count) {
          stableCount.current += 1;
          if (stableCount.current >= STABLE_POLLS) {
            clearInterval(timer);
            return;
          }
        }
        lastCount.current = count;
      } catch {
        // ignore fetch errors
      }
    };

    // Initial poll immediately
    poll();
    timer = setInterval(poll, POLL_INTERVAL);

    return () => {
      mounted.current = false;
      clearInterval(timer);
    };
  }, []);

  return version;
}
