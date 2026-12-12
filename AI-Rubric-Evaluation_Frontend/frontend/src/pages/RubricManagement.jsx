import { useEffect, useMemo, useState } from "react";
import {
  getAssessments,
  createAssessment,
  updateAssessment,
  updateAssessmentStatus,
  getAssessmentQuestions,
  createAssessmentQuestion,
  updateAssessmentQuestion,
  deleteAssessmentQuestion,
} from "../services/adminService";
import "./RubricManagement.css";

const emptyAssessment = {
  title: "",
  description: "",
  max_score: "50",
};

const emptyQuestion = {
  question_text: "",
  rubric: "",
  max_marks: "",
  display_order: "",
};

export default function RubricManagement() {
  const [assessments, setAssessments] = useState([]);
  const [selectedId, setSelectedId] = useState("");
  const [questions, setQuestions] = useState([]);
  const [assessmentForm, setAssessmentForm] = useState(emptyAssessment);
  const [questionForm, setQuestionForm] = useState(emptyQuestion);
  const [editingAssessment, setEditingAssessment] = useState(false);
  const [editingQuestionId, setEditingQuestionId] = useState(null);
  const [showAssessmentForm, setShowAssessmentForm] = useState(false);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const selectedAssessment = useMemo(
    () => assessments.find((item) => String(item.id) === String(selectedId)),
    [assessments, selectedId]
  );

  const totalMarks = questions.reduce(
    (sum, question) => sum + Number(question.max_marks || 0),
    0
  );

  async function loadAssessments(preferredId = selectedId) {
    const data = await getAssessments();
    const items = data.assessments || [];
    setAssessments(items);

    const nextId =
      items.some((item) => String(item.id) === String(preferredId))
        ? String(preferredId)
        : items.length
          ? String(items[0].id)
          : "";

    setSelectedId(nextId);
    return nextId;
  }

  async function loadQuestions(id) {
    if (!id) {
      setQuestions([]);
      return;
    }

    const data = await getAssessmentQuestions(id);
    setQuestions(data.questions || []);
  }

  useEffect(() => {
    async function initialize() {
      try {
        setLoading(true);
        const id = await loadAssessments("");
        await loadQuestions(id);
      } catch (err) {
        setError(err.message);
      } finally {
        setLoading(false);
      }
    }

    initialize();
  }, []);

  async function refreshQuestions() {
    await loadQuestions(selectedId);
  }

  async function handleAssessmentSubmit(event) {
    event.preventDefault();
    setError("");
    setMessage("");

    const payload = {
      title: assessmentForm.title.trim(),
      description: assessmentForm.description.trim() || null,
      max_score: Number(assessmentForm.max_score),
    };

    if (!payload.title || !Number.isFinite(payload.max_score) || payload.max_score <= 0) {
      setError("Enter an assessment title and a valid maximum score.");
      return;
    }

    try {
      setSaving(true);

      let preferredId = selectedId;

      if (editingAssessment && selectedId) {
        await updateAssessment(selectedId, payload);
        setMessage("Assessment updated successfully.");
      } else {
        const result = await createAssessment(payload);
        preferredId = String(result.assessment.id);
        setMessage("Assessment created successfully.");
      }

      const nextId = await loadAssessments(preferredId);
      await loadQuestions(nextId);

      setAssessmentForm(emptyAssessment);
      setEditingAssessment(false);
      setShowAssessmentForm(false);
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }

  }

  function startEditAssessment() {
    if (!selectedAssessment) return;

    setAssessmentForm({
      title: selectedAssessment.title || "",
      description: selectedAssessment.description || "",
      max_score: String(selectedAssessment.max_score),
    });
    setEditingAssessment(true);
    setShowAssessmentForm(true);
  }

  async function toggleAssessmentStatus() {
    if (!selectedAssessment) return;

    const action = selectedAssessment.is_active ? "deactivate" : "activate";
    if (!window.confirm(`Are you sure you want to ${action} this assessment?`)) {
      return;
    }

    try {
      setError("");
      setMessage("");
      await updateAssessmentStatus(
        selectedAssessment.id,
        !selectedAssessment.is_active
      );
      await loadAssessments(selectedId);
      setMessage(`Assessment ${action}d successfully.`);
    } catch (err) {
      setError(err.message);
    }
  }

  function startNewQuestion() {
    setQuestionForm({
      ...emptyQuestion,
      display_order: String(questions.length + 1),
    });
    setEditingQuestionId(null);
  }

  function startEditQuestion(question) {
    setQuestionForm({
      question_text: question.question_text,
      rubric: question.rubric,
      max_marks: String(question.max_marks),
      display_order: String(question.display_order),
    });
    setEditingQuestionId(question.id);
  }

  async function handleQuestionSubmit(event) {
    event.preventDefault();
    setError("");
    setMessage("");

    const payload = {
      question_text: questionForm.question_text.trim(),
      rubric: questionForm.rubric.trim(),
      max_marks: Number(questionForm.max_marks),
      display_order: Number(questionForm.display_order),
    };

    if (
      !payload.question_text ||
      !payload.rubric ||
      !Number.isFinite(payload.max_marks) ||
      payload.max_marks <= 0 ||
      !Number.isInteger(payload.display_order) ||
      payload.display_order < 1
    ) {
      setError("Complete all question fields with valid marks and order.");
      return;
    }

    try {
      setSaving(true);

      if (editingQuestionId) {
        await updateAssessmentQuestion(
          selectedId,
          editingQuestionId,
          payload
        );
        setMessage("Question updated successfully.");
      } else {
        await createAssessmentQuestion(selectedId, payload);
        setMessage("Question added successfully.");
      }

      setQuestionForm(emptyQuestion);
      setEditingQuestionId(null);
      await refreshQuestions();
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  }

  async function handleDeleteQuestion(question) {
    if (
      !window.confirm(
        `Delete question ${question.display_order}? This cannot be undone.`
      )
    ) {
      return;
    }

    try {
      setError("");
      setMessage("");
      await deleteAssessmentQuestion(selectedId, question.id);
      await refreshQuestions();
      setMessage("Question deleted successfully.");
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleAssessmentChange(event) {
    const id = event.target.value;
    setSelectedId(id);
    setQuestionForm(emptyQuestion);
    setEditingQuestionId(null);
    setError("");
    setMessage("");

    try {
      await loadQuestions(id);
    } catch (err) {
      setError(err.message);
      setQuestions([]);
    }
  }

  if (loading) {
    return <div className="rubric-loading">Loading assessment management...</div>;
  }

  return (
    <section className="rubric-page">
      <div className="rubric-page-heading">
        <div>
          <span className="rubric-eyebrow">ADMIN WORKSPACE</span>
          <h2>Rubric Management</h2>
          <p>Create assessments, define questions and manage scoring criteria.</p>
        </div>
        <button
          className="rubric-primary-button"
          onClick={() => {
            setAssessmentForm(emptyAssessment);
            setEditingAssessment(false);
            setShowAssessmentForm(!showAssessmentForm);
          }}
        >
          + New Assessment
        </button>
      </div>

      {error && <div className="rubric-alert error">{error}</div>}
      {message && <div className="rubric-alert success">{message}</div>}

      {showAssessmentForm && (
        <form className="rubric-panel rubric-form" onSubmit={handleAssessmentSubmit}>
          <h3>{editingAssessment ? "Edit Assessment" : "Create Assessment"}</h3>

          <label>
            Assessment title
            <input
              value={assessmentForm.title}
              onChange={(e) =>
                setAssessmentForm({ ...assessmentForm, title: e.target.value })
              }
              maxLength={200}
              required
            />
          </label>

          <label>
            Description
            <textarea
              rows={3}
              value={assessmentForm.description}
              onChange={(e) =>
                setAssessmentForm({
                  ...assessmentForm,
                  description: e.target.value,
                })
              }
            />
          </label>

          <label>
            Maximum score
            <input
              type="number"
              min="1"
              step="0.01"
              value={assessmentForm.max_score}
              onChange={(e) =>
                setAssessmentForm({
                  ...assessmentForm,
                  max_score: e.target.value,
                })
              }
              required
            />
          </label>

          <div className="rubric-form-actions">
            <button className="rubric-primary-button" disabled={saving}>
              {saving ? "Saving..." : editingAssessment ? "Save Changes" : "Create"}
            </button>
            <button
              type="button"
              className="rubric-secondary-button"
              onClick={() => setShowAssessmentForm(false)}
            >
              Cancel
            </button>
          </div>
        </form>
      )}

      <div className="rubric-panel">
        <div className="rubric-panel-heading">
          <div>
            <h3>Assessments</h3>
            <p>{assessments.length} assessment(s) found</p>
          </div>
          <select value={selectedId} onChange={handleAssessmentChange}>
            {assessments.length === 0 && <option value="">No assessments</option>}
            {assessments.map((item) => (
              <option key={item.id} value={item.id}>
                {item.title}
              </option>
            ))}
          </select>
        </div>

        {selectedAssessment && (
          <div className="rubric-assessment-details">
            <div>
              <h3>{selectedAssessment.title}</h3>
              <p>{selectedAssessment.description || "No description provided."}</p>
              <span className={`rubric-status ${selectedAssessment.is_active ? "active" : "inactive"}`}>
                {selectedAssessment.is_active ? "Active" : "Inactive"}
              </span>
            </div>
            <div className="rubric-assessment-actions">
              <strong>{selectedAssessment.max_score} total marks</strong>
              <button className="rubric-secondary-button" onClick={startEditAssessment}>
                Edit Assessment
              </button>
              <button className="rubric-secondary-button" onClick={toggleAssessmentStatus}>
                {selectedAssessment.is_active ? "Deactivate" : "Activate"}
              </button>
            </div>
          </div>
        )}
      </div>

      {selectedAssessment && (
        <div className="rubric-panel">
          <div className="rubric-panel-heading">
            <div>
              <h3>Questions and Scoring Rubrics</h3>
              <p>Define the expected answer and evaluation criteria for each question.</p>
            </div>
            <button className="rubric-primary-button" onClick={startNewQuestion}>
              + Add Question
            </button>
          </div>

          <div className="rubric-marks-summary">
            <span>Assigned marks</span>
            <strong>{totalMarks} / {selectedAssessment.max_score}</strong>
            <span>{questions.length} question(s)</span>
          </div>

          {questionForm.display_order !== "" && (
            <form className="rubric-form rubric-question-form" onSubmit={handleQuestionSubmit}>
              <h3>{editingQuestionId ? "Edit Question" : "Add Question"}</h3>

              <label>
                Question
                <textarea
                  rows={3}
                  value={questionForm.question_text}
                  onChange={(e) =>
                    setQuestionForm({ ...questionForm, question_text: e.target.value })
                  }
                  required
                />
              </label>

              <label>
                Rubric / Evaluation Criteria
                <textarea
                  rows={4}
                  value={questionForm.rubric}
                  onChange={(e) =>
                    setQuestionForm({ ...questionForm, rubric: e.target.value })
                  }
                  required
                />
              </label>

              <div className="rubric-inline-fields">
                <label>
                  Maximum marks
                  <input
                    type="number"
                    min="0.01"
                    step="0.01"
                    value={questionForm.max_marks}
                    onChange={(e) =>
                      setQuestionForm({ ...questionForm, max_marks: e.target.value })
                    }
                    required
                  />
                </label>
                <label>
                  Display order
                  <input
                    type="number"
                    min="1"
                    step="1"
                    value={questionForm.display_order}
                    onChange={(e) =>
                      setQuestionForm({ ...questionForm, display_order: e.target.value })
                    }
                    required
                  />
                </label>
              </div>

              <div className="rubric-form-actions">
                <button className="rubric-primary-button" disabled={saving}>
                  {saving ? "Saving..." : editingQuestionId ? "Update Question" : "Save Question"}
                </button>
                <button
                  type="button"
                  className="rubric-secondary-button"
                  onClick={() => {
                    setQuestionForm(emptyQuestion);
                    setEditingQuestionId(null);
                  }}
                >
                  Cancel
                </button>
              </div>
            </form>
          )}

          {questions.length === 0 ? (
            <div className="rubric-empty">
              <h4>No questions added yet</h4>
              <p>Add the first question and its scoring rubric to this assessment.</p>
            </div>
          ) : (
            <div className="rubric-question-list">
              {questions.map((question) => (
                <article className="rubric-question-card" key={question.id}>
                  <div className="rubric-question-top">
                    <span>QUESTION {question.display_order}</span>
                    <strong>{question.max_marks} marks</strong>
                  </div>
                  <h4>{question.question_text}</h4>
                  <div className="rubric-criteria">
                    <strong>Scoring criteria</strong>
                    <p>{question.rubric}</p>
                  </div>
                  <div className="rubric-form-actions">
                    <button
                      className="rubric-secondary-button"
                      onClick={() => startEditQuestion(question)}
                    >
                      Edit
                    </button>
                    <button
                      className="rubric-danger-button"
                      onClick={() => handleDeleteQuestion(question)}
                    >
                      Delete
                    </button>
                  </div>
                </article>
              ))}
            </div>
          )}
        </div>
      )}
    </section>
  );
}
