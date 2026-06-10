import { createContext, useContext, useState, useCallback, type ReactNode } from 'react';

export interface Toast {
  id: number;
  type: 'success' | 'error';
  message: string;
  autoDismiss?: boolean;
  leaving?: boolean;
}

interface ToastContextValue {
  addToast: (toast: Omit<Toast, 'id' | 'leaving'>) => void;
}

const ToastContext = createContext<ToastContextValue | null>(null);

let nextId = 0;

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<Toast[]>([]);

  const addToast = useCallback((t: Omit<Toast, 'id' | 'leaving'>) => {
    const id = nextId++;
    const toast: Toast = { ...t, id, leaving: false };
    setToasts((prev) => [...prev, toast]);

    if (t.autoDismiss !== false) {
      setTimeout(() => {
        // Start leave animation
        setToasts((prev) => prev.map((x) => (x.id === id ? { ...x, leaving: true } : x)));
        // Remove after animation
        setTimeout(() => {
          setToasts((prev) => prev.filter((x) => x.id !== id));
        }, 300);
      }, 3000);
    }
  }, []);

  const dismiss = useCallback((id: number) => {
    setToasts((prev) => prev.map((x) => (x.id === id ? { ...x, leaving: true } : x)));
    setTimeout(() => {
      setToasts((prev) => prev.filter((x) => x.id !== id));
    }, 300);
  }, []);

  return (
    <ToastContext.Provider value={{ addToast }}>
      {children}
      <div className="toast-container">
        {toasts.map((t) => (
          <div
            key={t.id}
            className={`toast toast-${t.type} ${t.leaving ? 'toast-leaving' : ''}`}
            onClick={() => dismiss(t.id)}
          >
            {t.message}
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast() {
  const ctx = useContext(ToastContext);
  if (!ctx) throw new Error('useToast must be used within ToastProvider');
  return ctx;
}
