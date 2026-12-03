// Where the access token lives.
//
// Trade-off (say this in the viva): a token readable by JavaScript can be stolen by an XSS bug.
// An httpOnly cookie avoids that but needs CSRF protection and backend changes. For this PoC the
// token goes in sessionStorage: gone when the tab closes, never shared across tabs, and React
// escapes everything it renders. A Content-Security-Policy is added in Phase 18/19.
//
// Every storage call is wrapped: private windows and blocked storage can throw.

const KEY = "inturns.token";
let memoryToken: string | null = null; // fallback when storage is unavailable

export function getToken(): string | null {
  try {
    return sessionStorage.getItem(KEY); // storage works: it is the single source of truth
  } catch {
    return memoryToken; // storage is blocked: use the in-memory copy
  }
}

export function setToken(token: string): void {
  memoryToken = token;
  try {
    sessionStorage.setItem(KEY, token);
  } catch {
    /* memory fallback is already set */
  }
}

export function clearToken(): void {
  memoryToken = null;
  try {
    sessionStorage.removeItem(KEY);
  } catch {
    /* nothing to clear */
  }
}
