
import { getAccessToken, logoutUser } from "./authService";

const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000"
).replace(/\/$/, "");

async function evaluationRequest(path, options = {}) {
  const token = getAccessToken();

  if (!token) {
    throw new Error("Your session has expired. Please log in again.");
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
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
        : "The request could not be completed."
    );
  }

  return data;
}

export function getAvailableAssessments() {
  return evaluationRequest("/api/assessments/available");
}

export function getAssessmentQuestions(assessmentId) {
  return evaluationRequest(
    `/api/assessments/${assessmentId}/questions`
  );
}

export function submitAssessment(assessmentId, answers) {
  return evaluationRequest("/api/submissions", {
    method: "POST",
    body: JSON.stringify({
      assessment_id: assessmentId,
      answers,
    }),
  });
}


export function evaluateWithAgents(payload) {
  return evaluationRequest("/api/multi-agent-evaluate", {
    method: "POST",
    body: JSON.stringify({
      question: payload.question,
      student_answer: payload.student_answer,
      rubric: payload.rubric,
      max_score: Number(payload.max_score),
    }),
  });
}
