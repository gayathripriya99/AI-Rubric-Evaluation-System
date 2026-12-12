
import { getAccessToken, logoutUser } from "./authService";

const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000"
).replace(/\/$/, "");

async function reviewerRequest(path, options = {}) {
  const token = getAccessToken();

  if (!token) {
    throw new Error("Your session has expired. Please log in again.");
  }

  const response = await fetch(`${API_BASE_URL}/api${path}`, {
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
    const detail = data.detail;

    throw new Error(
      typeof detail === "string"
        ? detail
        : detail?.message || "The reviewer request could not be completed."
    );
  }

  return data;
}

// Retrieve assignments belonging to the logged-in reviewer.
export function getMyReviewerAssignments() {
  return reviewerRequest("/reviewer/assignments/me");
}

// Retrieve complete details of an assigned submission.
export function getReviewerSubmission(submissionId) {
  return reviewerRequest(`/reviewer/submissions/${submissionId}`);
}

// Update an individual answer's evaluation and feedback.
export function updateReviewerEvaluation(
  submissionId,
  answerId,
  payload
) {
  return reviewerRequest(
    `/reviewer/submissions/${submissionId}/answers/${answerId}/evaluation`,
    {
      method: "PUT",
      body: JSON.stringify(payload),
    }
  );
}

// Approve all evaluations for an assigned submission.
export function approveReviewerSubmission(submissionId) {
  return reviewerRequest(
    `/reviewer/submissions/${submissionId}/approve`,
    {
      method: "POST",
    }
  );
}
