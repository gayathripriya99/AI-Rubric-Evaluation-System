
const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000"
).replace(/\/$/, "");

const TOKEN_KEY = "rubricai_access_token";
const USER_KEY = "rubricai_user";

export async function loginUser(email, password) {
  const response = await fetch(`${API_BASE_URL}/api/login`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      email: email.trim().toLowerCase(),
      password,
    }),
  });

  const data = await response.json();

  if (!response.ok) {
    throw new Error(data.detail || "Login failed. Please try again.");
  }

  if (!data.access_token || !data.user) {
    throw new Error("Invalid login response from the server.");
  }

  localStorage.setItem(TOKEN_KEY, data.access_token);
  localStorage.setItem(USER_KEY, JSON.stringify(data.user));

  return data.user;
}

export async function registerUser(fullName, email, password) {
  const response = await fetch(`${API_BASE_URL}/api/register`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      full_name: fullName.trim(),
      email: email.trim().toLowerCase(),
      password,
    }),
  });

  const data = await response.json();

  if (!response.ok) {
    const detail = data.detail;

    throw new Error(
      typeof detail === "string"
        ? detail
        : "Registration failed. Please check your details."
    );
  }

  if (!data.access_token || !data.user) {
    throw new Error("Invalid registration response from the server.");
  }

  localStorage.setItem(TOKEN_KEY, data.access_token);
  localStorage.setItem(USER_KEY, JSON.stringify(data.user));

  return data.user;
}
export function getAccessToken() {
  return localStorage.getItem(TOKEN_KEY);
}

export function getStoredUser() {
  const storedUser = localStorage.getItem(USER_KEY);

  if (!storedUser) {
    return null;
  }

  try {
    return JSON.parse(storedUser);
  } catch {
    localStorage.removeItem(USER_KEY);
    return null;
  }
}


export async function getCurrentUser() {
  const token = getAccessToken();

  if (!token) {
    return null;
  }

  let response;

  try {
    response = await fetch(`${API_BASE_URL}/api/me`, {
      headers: {
        Authorization: `Bearer ${token}`,
      },
    });
  } catch {
    throw new Error(
      "Unable to connect to the server. Please check your connection and try again."
    );
  }

  if (response.status === 401) {
    logoutUser();
    return null;
  }

  if (response.status === 403) {
    let errorData = {};

    try {
      errorData = await response.json();
    } catch {
      // Preserve the session if the response cannot be identified.
    }

    if (
      typeof errorData.detail === "string" &&
      errorData.detail.toLowerCase().includes("account is deactivated")
    ) {
      logoutUser();
      return null;
    }

    throw new Error(
      errorData.detail || "You do not have permission to access this resource."
    );
  }

  if (!response.ok) {
    throw new Error(
      "The server is temporarily unavailable. Your session has been preserved."
    );
  }

  let data;

  try {
    data = await response.json();
  } catch {
    throw new Error("The server returned an invalid session response.");
  }

  if (!data.user) {
    throw new Error("The server returned an invalid session response.");
  }

  localStorage.setItem(USER_KEY, JSON.stringify(data.user));

  return data.user;
}


export function logoutUser() {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
}
