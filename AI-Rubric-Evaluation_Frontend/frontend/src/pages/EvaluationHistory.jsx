import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  getMySubmissions,
  getSubmissionDetail,
} from "../services/dashboardService";
import "./EvaluationHistory.css";

function formatDate(value) {
  if (!value) return "Date unavailable";

  return new Date(value).toLocaleString("en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function getStatusLabel(status) {
  const labels = {
    completed: "Completed",
    manual_review: "Awaiting Manual Review",
    failed: "Failed",
    pending: "Pending",
  };

  return labels[status] || status || "Unknown";
}

function getQuestionStatus(item) {
  if (item.is_approved && item.evaluation_status === "human_reviewed") {
    return {
      label: "Human Reviewed & Approved",
      className: "human_reviewed",
    };
  }

  if (item.is_approved && item.evaluation_status === "verified") {
    return {
      label: "AI Verified & Reviewer Approved",
      className: "verified",
    };
  }

  if (item.evaluation_status === "verified") {
    return {
      label: "AI Verified",
      className: "verified",
    };
  }

  if (item.evaluation_status === "manual_review_required") {
    return {
      label: "Awaiting Manual Review",
      className: "manual_review",
    };
  }

  if (
    item.evaluation_status === "pending" ||
    item.score === null ||
    item.score === undefined
  ) {
    return {
      label: "Evaluation Pending",
      className: "pending",
    };
  }

  if (item.is_approved) {
    return {
      label: "Reviewer Approved",
      className: "human_reviewed",
    };
  }

  return {
    label: "Evaluation Available",
    className: "completed",
  };
}

function EvaluationHistory() {
  const [submissions, setSubmissions] = useState([]);
  const [selectedSubmission, setSelectedSubmission] = useState(null);
  const [loading, setLoading] = useState(true);
  const [detailLoading, setDetailLoading] = useState(false);
  const [error, setError] = useState("");
  const [detailError, setDetailError] = useState("");

  useEffect(() => {
    let active = true;

    async function loadHistory() {
      try {
        setLoading(true);
        setError("");

        const data = await getMySubmissions();

        if (active) setSubmissions(data.submissions || []);
      } catch (err) {
        if (active) {
          setError(err.message || "Unable to load evaluation history.");
        }
      } finally {
        if (active) setLoading(false);
      }
    }

    loadHistory();

    return () => {
      active = false;
    };
  }, []);

  async function openSubmission(submissionId) {
    try {
      setDetailLoading(true);
      setDetailError("");
      setSelectedSubmission(null);

      const data = await getSubmissionDetail(submissionId);
      setSelectedSubmission(data);
    } catch (err) {
      setDetailError(err.message || "Unable to load submission details.");
    } finally {
      setDetailLoading(false);
    }
  }

  return (
    <main className="evaluation-history">
      <section className="history-header">
        <div>
          <span className="history-eyebrow">STUDENT WORKSPACE</span>
          <h1>Evaluation History</h1>
          <p>
            Review your previous assessments, scores, feedback and
            improvement suggestions.
          </p>
        </div>
        <Link to="/assessment" className="history-primary-button">
          Take Assessment
        </Link>
      </section>

      {error && <div className="history-error" role="alert">{error}</div>}

      {loading ? (
        <div className="history-message">Loading your evaluation history...</div>
      ) : submissions.length === 0 ? (
        <section className="history-empty">
          <h2>No evaluation history yet</h2>
          <p>
            Your submitted assessments and evaluation results will appear here.
          </p>
          <Link to="/assessment" className="history-primary-button">
            Start Your First Assessment
          </Link>
        </section>
      ) : (
        <>
          <section className="history-summary">
            <div>
              <span>Total Submissions</span>
              <strong>{submissions.length}</strong>
            </div>
            <div>
              <span>Completed Evaluations</span>
              <strong>
                {submissions.filter((item) => item.status === "completed").length}
              </strong>
            </div>
            <div>
              <span>Awaiting Review</span>
              <strong>
                {submissions.filter((item) => item.status === "manual_review").length}
              </strong>
            </div>
          </section>

          <section className="history-list-section">
            <div className="history-section-heading">
              <h2>Your Submissions</h2>
              <span>{submissions.length} records</span>
            </div>

            <div className="history-table-wrapper">
              <table className="history-table">
                <thead>
                  <tr>
                    <th>Assessment</th>
                    <th>Submitted On</th>
                    <th>Status</th>
                    <th>Score</th>
                    <th>Action</th>
                  </tr>
                </thead>
                <tbody>
                  {submissions.map((item) => (
                    <tr key={item.submission_id}>
                      <td>
                        <strong>{item.assessment_title}</strong>
                        <small>Submission #{item.submission_id}</small>
                      </td>
                      <td>{formatDate(item.submitted_at)}</td>
                      <td>
                        <span className={`history-status history-status-${item.status}`}>
                          {getStatusLabel(item.status)}
                        </span>
                      </td>
                      <td>
                        {item.total_score !== null && item.total_score !== undefined
                          ? `${item.total_score} / ${item.max_score}`
                          : "Pending"}
                      </td>
                      <td>
                        <button
                          type="button"
                          className="history-view-button"
                          onClick={() => openSubmission(item.submission_id)}
                        >
                          View Results
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </>
      )}

      {detailLoading && (
        <div className="history-message">Loading submission details...</div>
      )}

      {detailError && (
        <div className="history-error" role="alert">{detailError}</div>
      )}

      {selectedSubmission && (
        <section className="history-detail">
          <div className="history-detail-header">
            <div>
              <span className="history-eyebrow">SUBMISSION DETAILS</span>
              <h2>{selectedSubmission.assessment_title}</h2>
              <p>Submitted: {formatDate(selectedSubmission.submitted_at)}</p>
            </div>
            <button
              type="button"
              className="history-close-button"
              onClick={() => setSelectedSubmission(null)}
            >
              Close Details
            </button>
          </div>

          <div className="history-detail-score">
            <span>Overall Score</span>
            <strong>
              {selectedSubmission.total_score !== null &&
              selectedSubmission.total_score !== undefined
                ? `${selectedSubmission.total_score} / ${selectedSubmission.max_score}`
                : "Pending"}
            </strong>
            <span>Status: {getStatusLabel(selectedSubmission.evaluation_status)}</span>
          </div>

          <h3>Question-wise Evaluation</h3>

          {selectedSubmission.question_results?.length ? (
            selectedSubmission.question_results.map((item) => (
              <article className="history-question-card" key={item.question_id}>
                <div className="history-question-heading">
                  <div>
                    <span>{item.title}</span>
                    <h4>
                      {item.score !== null && item.score !== undefined
                        ? `${item.score} / ${item.max_score} marks`
                        : `Pending / ${item.max_score} marks`}
                    </h4>
                    {(() => {
                      const questionStatus = getQuestionStatus(item);
                      return (
                        <span
                          className={`history-status history-status-${questionStatus.className}`}
                        >
                          {questionStatus.label}
                        </span>
                      );
                    })()}
                  </div>
                </div>

                <p className="history-question-text">{item.question}</p>

                {item.strengths?.length > 0 && (
                  <div className="history-feedback">
                    <h5>Strengths</h5>
                    <ul>
                      {item.strengths.map((value, index) => (
                        <li key={index}>{value}</li>
                      ))}
                    </ul>
                  </div>
                )}

                {item.missing_concepts?.length > 0 && (
                  <div className="history-feedback">
                    <h5>Missing Concepts</h5>
                    <ul>
                      {item.missing_concepts.map((value, index) => (
                        <li key={index}>{value}</li>
                      ))}
                    </ul>
                  </div>
                )}

                {item.feedback && (
                  <div className="history-feedback">
                    <h5>Evaluation Feedback</h5>
                    <p>{item.feedback}</p>
                  </div>
                )}

                {item.improvement_suggestion && (
                  <div className="history-feedback">
                    <h5>Improvement Suggestions</h5>
                    <p>{item.improvement_suggestion}</p>
                  </div>
                )}
              </article>
            ))
          ) : (
            <p>Question-wise results are not available yet.</p>
          )}
        </section>
      )}
    </main>
  );
}

export default EvaluationHistory;
