import { getAccessToken, logoutUser } from "./authService";

const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000"
).replace(/\/$/, "");

async function adminRequest(path, options = {}) {
  const token = getAccessToken();

  if (!token) {
    throw new Error("Your session has expired. Please log in again.");
  }

  const response = await fetch(`${API_BASE_URL}/api/admin${path}`, {
    ...options,
    headers: {
      Authorization: `Bearer ${token}`,
      ...(options.body ? { "Content-Type": "application/json" } : {}),
      ...options.headers,
    },
  });

  if (response.status === 401) {
    logoutUser();
    throw new Error("Your session has expired. Please log in again.");
  }

  const data = await response.json().catch(() => ({}));

  if (!response.ok) {
    throw new Error(
      typeof data.detail === "string"
        ? data.detail
        : "The request could not be completed."
    );
  }

  return data;
}

export function getAssessments() {
  return adminRequest("/assessments");
}

export function createAssessment(payload) {
  return adminRequest("/assessments", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function updateAssessment(id, payload) {
  return adminRequest(`/assessments/${id}`, {
    method: "PUT",
    body: JSON.stringify(payload),
  });
}

export function updateAssessmentStatus(id, isActive) {
  return adminRequest(
    `/assessments/${id}/status?is_active=${isActive}`,
    { method: "PATCH" }
  );
}

export function getAssessmentQuestions(id) {
  return adminRequest(`/assessments/${id}/questions`);
}

export function createAssessmentQuestion(id, payload) {
  return adminRequest(`/assessments/${id}/questions`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function updateAssessmentQuestion(id, questionId, payload) {
  return adminRequest(`/assessments/${id}/questions/${questionId}`, {
    method: "PUT",
    body: JSON.stringify(payload),
  });
}

export function deleteAssessmentQuestion(id, questionId) {
  return adminRequest(`/assessments/${id}/questions/${questionId}`, {
    method: "DELETE",
  });
}
export function getUnassignedSubmissions() {
  return adminRequest("/review-queue/unassigned");
}

export function getAdminReviewers() {
  return adminRequest("/users?role=reviewer&limit=100");
}

export function assignSubmission(payload) {
  return adminRequest("/reviewer-assignments", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}
export function getAnalyticsSummary() {
  return adminRequest("/analytics/summary");
}