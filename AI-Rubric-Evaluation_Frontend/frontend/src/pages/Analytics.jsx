
import { useCallback, useEffect, useState } from "react";
import { getAnalyticsSummary } from "../services/adminService";
import "./Analytics.css";

function MetricCard({ label, value, detail }) {
  return (
    <article className="analytics-metric-card">
      <span>{label}</span>
      <strong>{value ?? "—"}</strong>
      {detail && <small>{detail}</small>}
    </article>
  );
}

function formatPercentage(value) {
  return value === null || value === undefined
    ? "No scores yet"
    : `${Number(value).toFixed(2)}%`;
}

export default function Analytics() {
  const [analytics, setAnalytics] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadAnalytics = useCallback(async () => {
    try {
      setLoading(true);
      setError("");

      const result = await getAnalyticsSummary();
      setAnalytics(result);
    } catch (err) {
      setError(err.message || "Unable to load analytics.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAnalytics();
  }, [loadAnalytics]);

  if (loading) {
    return (
      <div className="analytics-loading">
        <div className="exam-spinner" />
        <p>Loading analytics...</p>
      </div>
    );
  }

  if (error) {
    return (
      <main className="analytics-page">
        <div className="analytics-error" role="alert">
          {error}
        </div>
        <button className="analytics-refresh" onClick={loadAnalytics}>
          Try Again
        </button>
      </main>
    );
  }

  if (!analytics) {
    return null;
  }

  const overview = analytics.overview || {};
  const assessments = analytics.assessment_performance || [];
  const reviewers = analytics.reviewer_workload || [];
  const usersByRole = analytics.users_by_role || {};
  const submissionsByStatus = analytics.submissions_by_status || {};

  return (
    <main className="analytics-page">
      <header className="analytics-header">
        <div>
          <span className="analytics-eyebrow">ADMINISTRATION</span>
          <h1>Analytics Dashboard</h1>
          <p>Monitor assessments, submissions and reviewer performance.</p>
        </div>

        <button
          className="analytics-refresh"
          onClick={loadAnalytics}
          disabled={loading}
        >
          Refresh Data
        </button>
      </header>

      <section className="analytics-section">
        <h2>Platform Overview</h2>

        <div className="analytics-metrics-grid">
          <MetricCard
            label="Total Users"
            value={overview.total_users}
            detail={`${overview.total_students ?? 0} students`}
          />

          <MetricCard
            label="Reviewers"
            value={overview.total_reviewers}
            detail="Active reviewer accounts"
          />

          <MetricCard
            label="Assessments"
            value={overview.total_assessments}
            detail={`${overview.active_assessments ?? 0} active`}
          />

          <MetricCard
            label="Total Submissions"
            value={overview.total_submissions}
            detail={`${overview.completed_submissions ?? 0} completed`}
          />

          <MetricCard
            label="Pending Submissions"
            value={overview.pending_submissions}
            detail="Not yet completed"
          />

          <MetricCard
            label="Average Score"
            value={formatPercentage(overview.average_score_percentage)}
            detail="Across completed submissions"
          />
        </div>
      </section>

      <section className="analytics-two-column">
        <article className="analytics-panel">
          <h2>Users by Role</h2>

          {Object.entries(usersByRole).length === 0 ? (
            <p className="analytics-empty">No user data available.</p>
          ) : (
            Object.entries(usersByRole).map(([role, count]) => {
              const percentage = overview.total_users
                ? (count / overview.total_users) * 100
                : 0;

              return (
                <div className="analytics-role-row" key={role}>
                  <div className="analytics-row-label">
                    <span>{role}</span>
                    <strong>{count}</strong>
                  </div>

                  <div className="analytics-progress-track">
                    <div
                      className="analytics-progress-fill role-fill"
                      style={{ width: `${percentage}%` }}
                    />
                  </div>
                </div>
              );
            })
          )}
        </article>

        <article className="analytics-panel">
          <h2>Submissions by Status</h2>

          {Object.entries(submissionsByStatus).length === 0 ? (
            <p className="analytics-empty">No submission data available.</p>
          ) : (
            Object.entries(submissionsByStatus).map(([status, count]) => (
              <div className="analytics-status-row" key={status}>
                <span>{status.replaceAll("_", " ")}</span>
                <strong>{count}</strong>
              </div>
            ))
          )}
        </article>
      </section>

      <section className="analytics-panel analytics-table-panel">
        <div className="analytics-panel-heading">
          <div>
            <h2>Assessment Performance</h2>
            <p>Submission volume and average scores by assessment.</p>
          </div>
          <span>{assessments.length} assessments</span>
        </div>

        {assessments.length === 0 ? (
          <p className="analytics-empty">No assessments available.</p>
        ) : (
          <div className="analytics-table-wrapper">
            <table className="analytics-table">
              <thead>
                <tr>
                  <th>Assessment</th>
                  <th>Status</th>
                  <th>Submissions</th>
                  <th>Average Score</th>
                </tr>
              </thead>

              <tbody>
                {assessments.map((assessment) => (
                  <tr key={assessment.assessment_id}>
                    <td>{assessment.assessment_title}</td>
                    <td>
                      <span
                        className={`analytics-badge ${
                          assessment.is_active ? "active" : "inactive"
                        }`}
                      >
                        {assessment.is_active ? "Active" : "Inactive"}
                      </span>
                    </td>
                    <td>{assessment.total_submissions}</td>
                    <td>
                      {formatPercentage(
                        assessment.average_score_percentage
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section className="analytics-panel analytics-table-panel">
        <div className="analytics-panel-heading">
          <div>
            <h2>Reviewer Workload</h2>
            <p>Track reviewer assignments and completion progress.</p>
          </div>
          <span>{reviewers.length} reviewers</span>
        </div>

        {reviewers.length === 0 ? (
          <p className="analytics-empty">No active reviewers available.</p>
        ) : (
          <div className="analytics-reviewer-list">
            {reviewers.map((reviewer) => {
              const percentage = reviewer.total_assignments
                ? (reviewer.completed_assignments /
                    reviewer.total_assignments) *
                  100
                : 0;

              return (
                <article
                  className="analytics-reviewer-card"
                  key={reviewer.reviewer_id}
                >
                  <div className="analytics-reviewer-info">
                    <div>
                      <h3>{reviewer.reviewer_name}</h3>
                      <p>{reviewer.reviewer_email}</p>
                    </div>

                    <strong>
                      {reviewer.completed_assignments}/
                      {reviewer.total_assignments} completed
                    </strong>
                  </div>

                  <div className="analytics-progress-track">
                    <div
                      className="analytics-progress-fill reviewer-fill"
                      style={{ width: `${percentage}%` }}
                    />
                  </div>

                  <div className="analytics-reviewer-footer">
                    <span>
                      Pending: {reviewer.pending_assignments}
                    </span>
                    <span>{percentage.toFixed(0)}% completed</span>
                  </div>
                </article>
              );
            })}
          </div>
        )}
      </section>
    </main>
  );
}
