import type { ReactNode } from "react";

export function Loading({ what = "data" }: { what?: string }) {
  return <p className="muted" role="status">Loading {what}…</p>;
}

export function ErrorBox({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="error" role="alert">
      <p>
        Could not reach the API: {message}. Check that it is running and that
        NEXT_PUBLIC_API_URL points to it.
      </p>
      {onRetry && (
        <button type="button" onClick={onRetry}>
          Try again
        </button>
      )}
    </div>
  );
}

export function Empty({ children }: { children: ReactNode }) {
  return <p className="empty">{children}</p>;
}

/** Shows loading and error states, then renders `children` with the data. */
export function Async<T>({
  state,
  what,
  children,
}: {
  state: { data: T | undefined; error: string | undefined; loading: boolean; reload: () => void };
  what?: string;
  children: (data: T) => ReactNode;
}) {
  if (state.error) return <ErrorBox message={state.error} onRetry={state.reload} />;
  if (state.data === undefined) return <Loading what={what} />;
  return <>{children(state.data)}</>;
}
