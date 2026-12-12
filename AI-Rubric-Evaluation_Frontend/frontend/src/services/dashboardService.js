
import { getAccessToken, logoutUser } from "./authService";

const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000"
).replace(/\/$/, "");

async function dashboardRequest(path) {
  const token = getAccessToken();

  if (!token) {
    throw new Error("Your session has expired. Please log in again.");
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    method: "GET",
    headers: {
      Authorization: `Bearer ${token}`,
    },
  });

  if (response.status === 401) {
    logoutUser();
    throw new Error("Your session has expired. Please log in again.");
  }

  const data = await response.json().catch(() => ({}));

  if (!response.ok) {
    throw new Error(
      data.detail || "Unable to load dashboard information."
    );
  }

  return data;
}

export function getMySubmissions() {
  return dashboardRequest("/api/submissions/me");
}

export function getAdminDashboard() {
  return dashboardRequest("/api/admin/dashboard");
}

export function getMyReviewerAssignments() {
  return dashboardRequest("/api/reviewer/assignments/me");
}


export function getSubmissionDetail(submissionId) {
  return dashboardRequest(`/api/submissions/${submissionId}`);
}
