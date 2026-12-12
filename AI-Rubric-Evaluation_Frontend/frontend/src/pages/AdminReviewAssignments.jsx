
import { useCallback, useEffect, useState } from "react";
import {
  getUnassignedSubmissions,
  getAdminReviewers,
  assignSubmission,
} from "../services/adminService";
import "./AdminReviewAssignments.css";

export default function AdminReviewAssignments() {
  const [submissions, setSubmissions] = useState([]);
  const [reviewers, setReviewers] = useState([]);
  const [selectedReviewers, setSelectedReviewers] = useState({});
  const [loading, setLoading] = useState(true);
  const [assigningId, setAssigningId] = useState(null);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const loadData = useCallback(async () => {
    try {
      setLoading(true);
      setError("");

      const [submissionResult, reviewerResult] = await Promise.all([
        getUnassignedSubmissions(),
        getAdminReviewers(),
      ]);

      setSubmissions(submissionResult.submissions || []);
      setReviewers(
        (reviewerResult.users || []).filter(
          (reviewer) => reviewer.role === "reviewer"
        )
      );
    } catch (err) {
      setError(err.message || "Unable to load review assignments.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  function handleReviewerChange(submissionId, reviewerId) {
    setSelectedReviewers((previous) => ({
      ...previous,
      [submissionId]: reviewerId,
    }));
  }

  async function handleAssign(submissionId) {
    const reviewerId = selectedReviewers[submissionId];

    if (!reviewerId) {
      setError("Please select a reviewer before assigning.");
      return;
    }

    try {
      setAssigningId(submissionId);
      setError("");
      setMessage("");

      const result = await assignSubmission({
        submission_id: Number(submissionId),
        reviewer_id: Number(reviewerId),
      });

      setMessage(result.message || "Submission assigned successfully.");

      setSelectedReviewers((previous) => {
        const updated = { ...previous };
        delete updated[submissionId];
        return updated;
      });

      await loadData();
    } catch (err) {
      setError(err.message || "Assignment failed.");
    } finally {
      setAssigningId(null);
    }
  }

  if (loading) {
    return (
      <div className="evaluation-waiting">
        <div className="exam-spinner" />
        <p>Loading unassigned submissions...</p>
      </div>
    );
  }

  return (
    <main className="admin-assignment-page">
      <header className="admin-assignment-header">
        <div>
          <span className="review-eyebrow">ADMINISTRATION</span>
          <h1>Review Assignments</h1>
          <p>
            Assign completed, failed, or partially evaluated submissions to available reviewers.
          </p>
        </div>

        <button
          type="button"
          className="assignment-refresh-button"
          onClick={loadData}
          disabled={loading || assigningId !== null}
        >
          Refresh
        </button>
      </header>

      {error && (
        <div className="assignment-alert error" role="alert">
          {error}
        </div>
      )}

      {message && (
        <div className="assignment-alert success" role="status">
          {message}
        </div>
      )}

      <section className="assignment-summary">
        <div>
          <span>Unassigned submissions</span>
          <strong>{submissions.length}</strong>
        </div>

        <div>
          <span>Available reviewers</span>
          <strong>{reviewers.length}</strong>
        </div>
      </section>

      <section className="assignment-panel">
        <div className="assignment-panel-heading">
          <div>
            <h2>Pending Assignment Queue</h2>
            <p>
              Select a reviewer for each submission that needs review.
            </p>
          </div>
          <span className="assignment-count">
            {submissions.length}
          </span>
        </div>

        {submissions.length === 0 ? (
          <div className="assignment-empty">
            <h3>All caught up!</h3>
            <p>There are no unassigned submissions at the moment.</p>
          </div>
        ) : reviewers.length === 0 ? (
          <div className="assignment-empty">
            <h3>No reviewers available</h3>
            <p>Create or activate a reviewer account before assigning submissions.</p>
          </div>
        ) : (
          <div className="assignment-list">
            {submissions.map((submission) => (
              <article
                className="assignment-card"
                key={submission.submission_id}
              >
                <div className="assignment-student-info">
                  <span className="assignment-submission-id">
                    Submission #{submission.submission_id}
                  </span>

                  <h3>{submission.assessment_title}</h3>

                  <p>{submission.student_name}</p>
                  <p>{submission.student_email}</p>

                  <div className="assignment-score">
                    Score:{" "}
                    <strong>
                      {submission.total_score ?? "—"} /{" "}
                      {submission.max_score ?? "—"}
                    </strong>
                  </div>

                  <span className="assignment-status">
                    {submission.submission_status}
                  </span>
                </div>

                <div className="assignment-controls">
                  <label htmlFor={`reviewer-${submission.submission_id}`}>
                    Assign reviewer
                  </label>

                  <select
                    id={`reviewer-${submission.submission_id}`}
                    value={selectedReviewers[submission.submission_id] || ""}
                    onChange={(event) =>
                      handleReviewerChange(
                        submission.submission_id,
                        event.target.value
                      )
                    }
                    disabled={assigningId !== null}
                  >
                    <option value="">Select a reviewer</option>

                    {reviewers.map((reviewer) => (
                      <option key={reviewer.id} value={reviewer.id}>
                        {reviewer.full_name} ({reviewer.email})
                      </option>
                    ))}
                  </select>

                  <button
                    type="button"
                    onClick={() => handleAssign(submission.submission_id)}
                    disabled={assigningId !== null}
                  >
                    {assigningId === submission.submission_id
                      ? "Assigning..."
                      : "Assign Submission"}
                  </button>
                </div>
              </article>
            ))}
          </div>
        )}
      </section>
    </main>
  );
}
