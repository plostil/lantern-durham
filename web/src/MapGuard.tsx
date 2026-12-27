import { Component, type ReactNode } from "react";

/** A fault in the map must not take the table and figures down with it. */
export class MapGuard extends Component<{ children: ReactNode }> {
  state = { failed: false };
  static getDerivedStateFromError = () => ({ failed: true });
  render() {
    return this.state.failed
      ? <p className="note" role="alert">The map stopped working. Reload the page to try again. Use the Table button above for the same figures.</p>
      : this.props.children;
  }
}
