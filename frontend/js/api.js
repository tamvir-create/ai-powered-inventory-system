/* API client and session handling.
   The backend serves this UI and the API from the same origin. */

class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
  }
}

const Api = (() => {
  const SESSION_KEY = 'swp_inventory_session';

  function getSession() {
    try {
      return JSON.parse(sessionStorage.getItem(SESSION_KEY) || 'null');
    } catch (_err) {
      return null;
    }
  }

  function setSession(session) {
    sessionStorage.setItem(SESSION_KEY, JSON.stringify(session));
  }

  function clearSession() {
    sessionStorage.removeItem(SESSION_KEY);
  }

  function user() {
    const session = getSession();
    return session ? session.user : null;
  }

  function token() {
    const session = getSession();
    return session ? session.token : null;
  }

  function extractDetail(data, status) {
    if (data && typeof data === 'object') {
      if (typeof data.detail === 'string') return data.detail;
      if (Array.isArray(data.detail)) {
        return data.detail
          .map((item) => {
            const field = Array.isArray(item.loc) ? item.loc[item.loc.length - 1] : '';
            return field ? `${field}: ${item.msg}` : item.msg;
          })
          .join(' · ');
      }
      if (typeof data.message === 'string') return data.message;
    }
    if (typeof data === 'string' && data.trim()) return data;
    return `Request failed (${status}).`;
  }

  async function request(method, path, options = {}) {
    const headers = {};
    const authToken = token();
    if (authToken) headers.Authorization = `Bearer ${authToken}`;

    let body;
    if (options.form) {
      headers['Content-Type'] = 'application/x-www-form-urlencoded';
      body = new URLSearchParams(options.form).toString();
    } else if (options.body !== undefined) {
      headers['Content-Type'] = 'application/json';
      body = JSON.stringify(options.body);
    }

    let res;
    try {
      res = await fetch(path, { method, headers, body });
    } catch (_err) {
      throw new ApiError('Cannot reach the server. Check that the backend is running.', 0);
    }

    if (res.status === 401 && path !== '/auth/login') {
      clearSession();
      if (location.hash !== '#/login') location.hash = '#/login';
    }

    const text = await res.text();
    let data = null;
    if (text) {
      try {
        data = JSON.parse(text);
      } catch (_err) {
        data = text;
      }
    }

    if (!res.ok) throw new ApiError(extractDetail(data, res.status), res.status);
    return data;
  }

  async function login(username, password) {
    const result = await request('POST', '/auth/login', { form: { username, password } });
    setSession({ token: result.access_token, user: result.user });
    return result;
  }

  async function logout() {
    try {
      if (token()) await request('POST', '/auth/logout');
    } catch (_err) {
      /* JWT is stateless; clearing the local session is enough. */
    }
    clearSession();
  }

  const get = (path, options) => request('GET', path, options);
  const post = (path, body, options = {}) => request('POST', path, { ...options, body });
  const patch = (path, body) => request('PATCH', path, { body });
  const del = (path) => request('DELETE', path);

  function query(params) {
    const search = new URLSearchParams();
    Object.entries(params || {}).forEach(([key, value]) => {
      if (value !== undefined && value !== null && value !== '') search.set(key, value);
    });
    const text = search.toString();
    return text ? `?${text}` : '';
  }

  return { get, post, patch, del, login, logout, user, token, query, isLoggedIn: () => Boolean(token()) };
})();
