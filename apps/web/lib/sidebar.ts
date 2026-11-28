/** Saved by the sidebar toggle in the browser; read by the root layout on each request. */
export const sidebarCookie = "govcopilot-sidebar";

export function isSidebarCollapsed(value: unknown): boolean { return value === "collapsed"; }
