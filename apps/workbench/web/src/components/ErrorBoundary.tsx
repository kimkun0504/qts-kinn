import { Component, type ErrorInfo, type ReactNode } from "react";
import { Button } from "./ui/Button";
import { EmptyState } from "./ui/EmptyState";

interface State {
  error: Error | null;
}

export class ErrorBoundary extends Component<{ children: ReactNode }, State> {
  state: State = { error: null };

  static getDerivedStateFromError(error: Error): State {
    return { error };
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error(error, info.componentStack);
    if (isStaleChunk(error) && reloadOnce()) window.location.reload();
  }

  render() {
    if (!this.state.error) return this.props.children;
    return (
      <EmptyState title="This page stopped with an error">
        <span className="block">{this.state.error.message}</span>
        <span className="mt-3 inline-flex gap-2">
          <Button onClick={() => this.setState({ error: null })}>Try again</Button>
          <Button onClick={() => window.location.reload()}>Reload the Workbench</Button>
        </span>
      </EmptyState>
    );
  }
}

/** After the Workbench is rebuilt, an open page asks for a file the new build renamed. That is
 *  not a bug in the page: reload it to pick up the new build. */
export function isStaleChunk(error: Error): boolean {
  return /Failed to fetch dynamically imported module|Importing a module script failed|error loading dynamically imported module/i.test(error.message);
}

const RELOADED = "kinn.reloaded-for-build";

/** True at most once in half a minute, so a file that is truly missing cannot reload forever. */
export function reloadOnce(now = Date.now(), storage: Pick<Storage, "getItem" | "setItem"> = window.sessionStorage): boolean {
  try {
    const last = Number(storage.getItem(RELOADED) ?? 0);
    if (now - last < 30_000) return false;
    storage.setItem(RELOADED, String(now));
    return true;
  } catch {
    return false;
  }
}
