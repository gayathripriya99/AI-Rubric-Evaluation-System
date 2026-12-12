import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  getMySubmissions,
  getAdminDashboard,
  getMyReviewerAssignments,
} from "../services/dashboardService";
import "./Dashboard.css";

function FeedbackList({ title, items }) {
  if (!items || (Array.isArray(items) && items.length === 0)) {
    return null;
  }

  const list = Array.isArray(items) ? items : [items];

  return (
    <div className="feedback-section">
      <h4>{title}</h4>
      <ul>
        {list.map((item, index) => (
          <li key={index}>{String(item)}</li>
        ))}
      </ul>
    </div>
  );
}

function LoadingDashboard() {
  return (
    <div className="evaluation-waiting">
      <div className="exam-spinner" />
      <p>Loading your dashboard...</p>
    </div>
  );
}

function AdminDashboard({ data }) {
  const stats = data?.statistics || {};
  const users = stats.users || {};
  const assessments = stats.assessments || {};
  const submissions = stats.submissions || {};
  const reviews = stats.reviews || {};
  const evaluations = stats.evaluations || {};

  const cards = [
    {
      label: "Total Users",
      value: users.total ?? 0,
      detail: `${users.students ?? 0} students`,
      icon: "U",
      color: "blue",
    },
    {
      label: "Assessments",
      value: assessments.total ?? 0,
      detail: `${assessments.active ?? 0} active`,
      icon: "A",
      color: "purple",
    },
    {
      label: "Submissions",
      value: submissions.total ?? 0,
      detail: "Total submitted",
      icon: "S",
      color: "green",
    },
    {
      label: "Pending Reviews",
      value: reviews.pending ?? 0,
      detail: `${reviews.completed ?? 0} completed`,
      icon: "R",
      color: "orange",
    },
    {
      label: "AI Evaluations",
      value: evaluations.total ?? 0,
      detail: `${evaluations.approved ?? 0} approved`,
      icon: "AI",
      color: "pink",
    },
    {
      label: "Reviewers",
      value: users.reviewers ?? 0,
      detail: `${users.admins ?? 0} administrators`,
      icon: "T",
      color: "cyan",
    },
  ];

  return (
    <section className="role-dashboard">
      <div className="role-dashboard-hero admin-hero">
        <div>
          <span className="dashboard-eyebrow">ADMINISTRATION</span>
          <h1>Welcome, {data?.admin?.full_name || "Administrator"}</h1>
          <p>
            Monitor users, assessments, submissions and evaluation
            workflows from one place.
          </p>
        </div>
        <div className="dashboard-hero-symbol">A</div>
      </div>

      <div className="dashboard-section-heading">
        <div>
          <span className="dashboard-eyebrow">PLATFORM OVERVIEW</span>
          <h2>System Statistics</h2>
          <p>Live figures retrieved from the application database.</p>
        </div>
      </div>

      <div className="role-stat-grid">
        {cards.map((card) => (
          <article className="role-stat-card" key={card.label}>
            <div className={`role-stat-icon ${card.color}`}>
              {card.icon}
            </div>
            <span>{card.label}</span>
            <strong>{card.value}</strong>
            <small>{card.detail}</small>
          </article>
        ))}
      </div>

      <div className="dashboard-section-heading">
        <div>
          <span className="dashboard-eyebrow">QUICK ACCESS</span>
          <h2>Manage Your Platform</h2>
          <p>Continue working on the main administration tasks.</p>
        </div>
      </div>

      <div className="dashboard-shortcut-grid">
        <Link to="/rubrics" className="dashboard-shortcut">
          <span className="shortcut-icon purple">R</span>
          <div>
            <h3>Rubric Management</h3>
            <p>Create assessments, questions and scoring criteria.</p>
          </div>
          <span className="shortcut-arrow">{"->"}</span>
        </Link>

        <Link to="/review-queue" className="dashboard-shortcut">
          <span className="shortcut-icon orange">Q</span>
          <div>
            <h3>Review Queue</h3>
            <p>Access the human-review workflow.</p>
          </div>
          <span className="shortcut-arrow">{"->"}</span>
        </Link>

<Link to="/review-assignments" className="dashboard-shortcut">
  <span className="shortcut-icon cyan">AR</span>
  <div>
    <h3>Review Assignments</h3>
    <p>Assign unreviewed submissions to reviewers.</p>
  </div>
  <span className="shortcut-arrow">{"->"}</span>
</Link>

        <Link to="/analytics" className="dashboard-shortcut">
          <span className="shortcut-icon green">A</span>
          <div>
            <h3>Analytics</h3>
            <p>Explore assessment performance and trends.</p>
          </div>
          <span className="shortcut-arrow">{"->"}</span>
        </Link>
      </div>
    </section>
  );
}

function ReviewerDashboard({ data }) {
  const assignments = data?.assignments || [];
  const pending = assignments.filter(
    (item) => ["assigned", "in_review"].includes(item.assignment_status)
  ).length;
  const completed = assignments.filter(
    (item) => item.assignment_status === "completed"
  ).length;

  return (
    <section className="role-dashboard">
      <div className="role-dashboard-hero reviewer-hero">
        <div>
          <span className="dashboard-eyebrow">REVIEWER WORKSPACE</span>
          <h1>Your Review Assignments</h1>
          <p>
            Review assigned student submissions and track your review
            progress.
          </p>
        </div>
        <div className="dashboard-hero-symbol">R</div>
      </div>

      <div className="role-stat-grid reviewer-stat-grid">
        <article className="role-stat-card">
          <div className="role-stat-icon blue">T</div>
          <span>Total Assignments</span>
          <strong>{data?.total_assignments ?? assignments.length}</strong>
          <small>Assigned to you</small>
        </article>
        <article className="role-stat-card">
          <div className="role-stat-icon orange">P</div>
          <span>Pending Reviews</span>
          <strong>{pending}</strong>
          <small>Awaiting completion</small>
        </article>
        <article className="role-stat-card">
          <div className="role-stat-icon green">C</div>
          <span>Completed Reviews</span>
          <strong>{completed}</strong>
          <small>Successfully completed</small>
        </article>
      </div>

      <div className="dashboard-section-heading">
        <div>
          <span className="dashboard-eyebrow">YOUR WORKLOAD</span>
          <h2>Assigned Submissions</h2>
          <p>Only submissions assigned to your reviewer account are shown.</p>
        </div>
      </div>

      {assignments.length === 0 ? (
        <div className="dashboard-empty-state">
          <div className="empty-state-icon">R</div>
          <h3>No assignments yet</h3>
          <p>New review assignments will appear here when an administrator assigns them to you.</p>
        </div>
      ) : (
        <div className="reviewer-assignment-list">
          {assignments.map((item) => (
            <article className="reviewer-assignment-card" key={item.assignment_id}>
              <div className="assignment-card-main">
                <div className="assignment-avatar">
                  {(item.student_name || "S").charAt(0).toUpperCase()}
                </div>
                <div>
                  <span className="assignment-label">
                    SUBMISSION #{item.submission_id}
                  </span>
                  <h3>{item.assessment_title}</h3>
                  <p>{item.student_name} - {item.student_email}</p>
                </div>
              </div>

              <div className="assignment-card-meta">
                <span className={`assignment-status ${
                  item.assignment_status === "completed" ? "completed" : "pending"
                }`}>
                  {(item.assignment_status || "unknown").replace("_", " ")}
                </span>
                <strong>
                  {item.total_score !== null
                    ? `${item.total_score} / ${item.max_score}`
                    : `Pending / ${item.max_score}`}
                </strong>
                <small>
                  Assigned: {item.assigned_at
                    ? new Date(item.assigned_at).toLocaleDateString()
                    : "N/A"}
                </small>
              </div>
            </article>
          ))}
        </div>
      )}

      <Link to="/evaluation" className="dashboard-primary-button">
        Open Evaluation Workspace
      </Link>
    </section>
  );
}

function StudentDashboard({ submissions, error }) {
  const latestEvaluation = submissions[0] || null;
  const questionResults = latestEvaluation?.question_results || [];
  const score = latestEvaluation?.total_score;
  const maxScore = latestEvaluation?.max_score ?? 50;

  const percentage =
    score !== undefined && score !== null && maxScore > 0
      ? ((score / maxScore) * 100).toFixed(1)
      : null;

  const status = latestEvaluation
    ? latestEvaluation.status === "manual_review"
      ? "Awaiting Manual Review"
      : latestEvaluation.status === "failed"
        ? "Evaluation Failed"
        : "Evaluation Completed"
    : "No Submission Yet";

  return (
    <div className="student-dashboard">
      <section className="dashboard-welcome">
        <div>
          <span>RUBRIC AI ASSESSMENT SYSTEM</span>
          <h1>Assessment Dashboard</h1>
          <p>
            Track your submissions, review your AI evaluation
            results and identify areas for improvement.
          </p>
        </div>
        <Link to="/assessment" className="dashboard-primary-button">
          Start Assessment
        </Link>
      </section>

      {error && <div className="login-error" role="alert">{error}</div>}

      <section className="dashboard-stat-grid">
        <article className="dashboard-stat">
          <span>Assessment Status</span>
          <h2>{status}</h2>
          <small>Latest submission</small>
        </article>
        <article className="dashboard-stat">
          <span>Latest Score</span>
          <h2>{score !== undefined && score !== null ? `${score} / ${maxScore}` : "--"}</h2>
          <small>Overall marks</small>
        </article>
        <article className="dashboard-stat">
          <span>Percentage</span>
          <h2>{percentage !== null ? `${percentage}%` : "--"}</h2>
          <small>Overall performance</small>
        </article>
        <article className="dashboard-stat">
          <span>Total Submissions</span>
          <h2>{submissions.length}</h2>
          <small>Saved in PostgreSQL</small>
        </article>
      </section>

      <section className="dashboard-result">
        <div className="dashboard-result-heading">
          <div>
            <span className="dashboard-section-label">LATEST RESULT</span>
            <h2>Your Rubric Evaluation</h2>
          </div>
          <span className="dashboard-status">{status}</span>
        </div>

        {!latestEvaluation ? (
          <div className="dashboard-empty">
            <h3>No assessment submitted yet</h3>
            <p>
              Complete your examination to view your scores,
              feedback and improvement suggestions.
            </p>
            <Link to="/assessment" className="dashboard-primary-button">
              Start Assessment
            </Link>
          </div>
        ) : (
          <div className="dashboard-result-content">
            <div className="dashboard-success-banner">
              <span>OK</span>
              <div>
                <strong>
                  {latestEvaluation.status === "manual_review"
                    ? "Your assessment requires manual review."
                    : latestEvaluation.status === "failed"
                      ? "Your assessment evaluation failed."
                      : "Your assessment results are saved!"}
                </strong>
                <p>{latestEvaluation.assessment_title}</p>
              </div>
            </div>

            <div className="dashboard-score">
              <span>Overall Assessment Score</span>
              <strong>
                {score !== null && score !== undefined
                  ? `${score} / ${maxScore}`
                  : "Pending"}
              </strong>
              <div className="score-progress">
                <div
                  className="score-progress-fill"
                  style={{
                    width: `${Math.min(100, Math.max(0, Number(percentage) || 0))}%`,
                  }}
                />
              </div>
              <p>
                {percentage !== null
                  ? `${percentage}% overall performance`
                  : "Evaluation results are not available yet."}
              </p>
            </div>

            <div className="question-results-heading">
              <h3>Question-wise Evaluation</h3>
              <p>Review the marks and detailed feedback for each answer.</p>
            </div>

            {questionResults.length === 0 ? (
              <p>No individual question results are available yet.</p>
            ) : (
              questionResults.map((item) => (
                <article className="question-result-card" key={item.question_id}>
                  <div className="question-result-header">
                    <div>
                      <span>QUESTION {String(item.question_id).padStart(2, "0")}</span>
                      <h3>{item.title}</h3>
                    </div>
                    <div className="question-result-score">
                      <strong>{item.score ?? "Pending"}</strong>
                      <span>/ {item.max_score} marks</span>
                    </div>
                  </div>
                  <p className="question-result-text">{item.question}</p>
                  <FeedbackList title="Strengths" items={item.strengths} />
                  <FeedbackList title="Missing Concepts" items={item.missing_concepts} />
                  {item.feedback && (
                    <div className="feedback-section">
                      <h4>AI Feedback</h4>
                      <p>{item.feedback}</p>
                    </div>
                  )}
                  {item.improvement_suggestion && (
                    <div className="feedback-section improvement-feedback">
                      <h4>Improvement Suggestions</h4>
                      <p>{item.improvement_suggestion}</p>
                    </div>
                  )}
                </article>
              ))
            )}

            <p className="dashboard-result-note">
              Your assessment records and evaluation results are retrieved from PostgreSQL.
            </p>
            <Link to="/assessment" className="dashboard-primary-button">
              Take Another Assessment
            </Link>
          </div>
        )}
      </section>
    </div>
  );
}

export default function Dashboard({ user }) {
  const role = user?.role?.toLowerCase() || "student";

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [submissions, setSubmissions] = useState([]);
  const [adminData, setAdminData] = useState(null);
  const [reviewerData, setReviewerData] = useState(null);

  useEffect(() => {
    let cancelled = false;

    async function loadDashboard() {
      setLoading(true);
      setError("");

      try {
        if (role === "admin") {
          const data = await getAdminDashboard();
          if (!cancelled) setAdminData(data);
        } else if (role === "reviewer") {
          const data = await getMyReviewerAssignments();
          if (!cancelled) setReviewerData(data);
        } else {
          const data = await getMySubmissions();
          if (!cancelled) setSubmissions(data.submissions || []);
        }
      } catch (err) {
        if (!cancelled) setError(err.message || "Unable to load dashboard.");
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    loadDashboard();

    return () => {
      cancelled = true;
    };
  }, [role]);

  if (loading) return <LoadingDashboard />;

  if (role === "admin") {
    return error
      ? <div className="login-error" role="alert">{error}</div>
      : <AdminDashboard data={adminData} />;
  }

  if (role === "reviewer") {
    return error
      ? <div className="login-error" role="alert">{error}</div>
      : <ReviewerDashboard data={reviewerData} />;
  }

  return <StudentDashboard submissions={submissions} error={error} />;
}
