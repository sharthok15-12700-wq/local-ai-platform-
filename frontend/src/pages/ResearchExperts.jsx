// frontend/src/pages/ResearchExperts.jsx

import { useEffect, useState } from "react";
import { BACKEND_URL, getKbSources } from "../api/backend";


const KNOWLEDGE_LABELS = {
  research_context: "Research Context",
  datasets_evidence: "Data / Datasets",
  model_architecture: "Model / Architecture",
  methods_training: "Method / Training",
  results_performance: "Results / Performance",
  conclusion_usefulness: "Conclusion / Usefulness",
};

function isCorrectionSupported(correction) {
  if (correction?.support_score !== null && correction?.support_score !== undefined) {
    const score = Number(correction.support_score);
    if (Number.isFinite(score)) {
      return score >= 0.40;
    }
  }

  const value = correction?.is_supported;
  if (value === null || value === undefined) return false;
  if (typeof value === "boolean") return value;
  if (typeof value === "number") return value === 1;
  if (typeof value === "string") {
    const normalized = value.trim().toLowerCase();
    return ["true", "1", "yes", "supported"].includes(normalized);
  }
  return false;
}


export default function ResearchExperts({
  selectedSources = [],
  onOpenDocument,
  onActivateExpert,
  onGoToAssistant,
}) {
  const [experts, setExperts] = useState([]);
  const [selectedExpert, setSelectedExpert] = useState(null);

  const [loading, setLoading] = useState(false);
  const [creating, setCreating] = useState(false);
  const [deletingId, setDeletingId] = useState(null);

  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const [showCreate, setShowCreate] = useState(false);
  const [expertName, setExpertName] = useState("");
  const [researchFocus, setResearchFocus] = useState("");
  const [expertHistory, setExpertHistory] = useState([]);
  const [expertHistoryLoading, setExpertHistoryLoading] = useState(false);

  // -------------------------------------------------------
  // Load saved Experts
  // -------------------------------------------------------

  async function loadExperts() {
    setLoading(true);
    setError("");

    try {
      const res = await fetch(
        `${BACKEND_URL}/research-experts`
      );

      const data = await res.json();

      if (!res.ok) {
        throw new Error(
          data?.detail || "Failed to load Research Experts."
        );
      }

      setExperts(
        Array.isArray(data) ? data : []
      );

      // Refresh currently opened Expert if it exists.
      if (selectedExpert) {
        const updated = Array.isArray(data)
          ? data.find((e) => e.id === selectedExpert.id)
          : null;

        if (updated) {
          setSelectedExpert(updated);
        }
      }
    } catch (err) {
      setError(
        String(
          err?.message ||
          "Research Experts could not be loaded."
        )
      );
    } finally {
      setLoading(false);
    }
  }


  useEffect(() => {
    loadExperts();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);


  async function loadExpertHistory(expertId) {
    if (!expertId) {
      setExpertHistory([]);
      return;
    }

    setExpertHistoryLoading(true);

    try {
      const res = await fetch(
        `${BACKEND_URL}/research-experts/${expertId}/history?limit=100`
      );

      const data = await res.json();

      if (!res.ok) {
        throw new Error(
          data?.detail ||
          "Expert conversation history could not be loaded."
        );
      }

      setExpertHistory(
        Array.isArray(data) ? data : []
      );
    } catch (err) {
      console.error(err);
      setExpertHistory([]);
    } finally {
      setExpertHistoryLoading(false);
    }
  }


  // -------------------------------------------------------
  // Open one Expert
  // -------------------------------------------------------

  async function openExpert(expertId) {
    setError("");
    setMessage("");

    try {
      const res = await fetch(
        `${BACKEND_URL}/research-experts/${expertId}`
      );

      const data = await res.json();

      if (!res.ok) {
        throw new Error(
          data?.detail || "Failed to open Research Expert."
        );
      }

      setSelectedExpert(data);
      await loadExpertHistory(data.id);
    } catch (err) {
      setError(
        String(
          err?.message ||
          "Research Expert could not be opened."
        )
      );
    }
  }


  // -------------------------------------------------------
  // Create Expert + build structured profile
  // -------------------------------------------------------

  async function createExpert() {
    const name = expertName.trim();
    const focus = researchFocus.trim();

    setError("");
    setMessage("");

    if (!name) {
      setError("Please give the Research Expert a name.");
      return;
    }

    if (!selectedSources.length) {
      setError(
        "Select at least one research document before creating an Expert."
      );
      return;
    }

    // Preflight: verify selected sources are indexed (client-side friendly check)
    try {
      const srcRes = await getKbSources();
      const indexed = Array.isArray(srcRes.sources) ? srcRes.sources : [];
      const missing = selectedSources.filter((s) => !indexed.includes(s));
      if (missing.length) {
        setError(
          `One or more selected sources are not indexed: ${missing.join(", ")}`
        );
        return;
      }
    } catch (e) {
      // If the check failed for some reason, continue and rely on backend validation
      console.warn("Could not verify indexed sources before creating expert", e);
    }

    setCreating(true);

    try {
      // Step 1 — save persistent Expert.
      const createRes = await fetch(
        `${BACKEND_URL}/research-experts`,
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            name,
            research_focus: focus || null,
            sources: selectedSources,
          }),
        }
      );

      const created = await createRes.json();

      if (!createRes.ok) {
        const detail =
          typeof created?.detail === "string"
            ? created.detail
            : created?.detail?.message;

        throw new Error(
          detail || "Research Expert could not be created."
        );
      }

      // Step 2 — give the backend a short buffer, then build structured knowledge profile.
      // Wait 8 seconds to allow any background indexing to settle before
      // requesting the profile generation. Show a loading indicator instead of a long text.
      setMessage("");
      await new Promise((resolve) => setTimeout(resolve, 8000));

      const profileRes = await fetch(
        `${BACKEND_URL}/research-experts/${created.id}/generate-profile`,
        {
          method: "POST",
        }
      );

      const profiled = await profileRes.json();

      if (!profileRes.ok) {
        throw new Error(
          profiled?.detail ||
          "Expert was saved, but its research profile could not be built."
        );
      }

      setSelectedExpert(profiled);

      setExpertName("");
      setResearchFocus("");
      setShowCreate(false);

      setMessage(
        "Research Expert created successfully from the selected research materials."
      );

      await loadExperts();

    } catch (err) {
      setError(
        String(
          err?.message ||
          "Research Expert could not be created."
        )
      );
    } finally {
      setCreating(false);
    }
  }


  // -------------------------------------------------------
  // Regenerate structured profile
  // -------------------------------------------------------

  async function regenerateProfile() {
    if (!selectedExpert?.id) return;

    setLoading(true);
    setError("");
    setMessage("");

    try {
      const res = await fetch(
        `${BACKEND_URL}/research-experts/${selectedExpert.id}/generate-profile`,
        {
          method: "POST",
        }
      );

      const data = await res.json();

      if (!res.ok) {
        throw new Error(
          data?.detail ||
          "Research Expert profile could not be rebuilt."
        );
      }

      setSelectedExpert(data);

      setMessage(
        "Research Expert knowledge profile refreshed."
      );

      await loadExperts();

    } catch (err) {
      setError(
        String(
          err?.message ||
          "Research Expert profile could not be refreshed."
        )
      );
    } finally {
      setLoading(false);
    }
  }


  // -------------------------------------------------------
  // Delete Expert
  // -------------------------------------------------------

  async function deleteExpert(expert) {
    if (!expert?.id) return;

    const ok = window.confirm(
      `Delete the Research Expert "${expert.name}"?\n\nThe original research documents will not be deleted.`
    );

    if (!ok) return;

    setDeletingId(expert.id);
    setError("");
    setMessage("");

    try {
      const res = await fetch(
        `${BACKEND_URL}/research-experts/${expert.id}`,
        {
          method: "DELETE",
        }
      );

      const data = await res.json();

      if (!res.ok) {
        throw new Error(
          data?.detail ||
          "Research Expert could not be deleted."
        );
      }

      if (selectedExpert?.id === expert.id) {
        setSelectedExpert(null);
      }

      setMessage("Research Expert deleted.");

      await loadExperts();

    } catch (err) {
      setError(
        String(
          err?.message ||
          "Research Expert could not be deleted."
        )
      );
    } finally {
      setDeletingId(null);
    }
  }


  // -------------------------------------------------------
  // Render knowledge area
  // -------------------------------------------------------

  function renderKnowledgeSection(key, items) {
    if (!Array.isArray(items) || items.length === 0) {
      return null;
    }

    return (
      <div
        className="rm-expert-knowledge-section"
        key={key}
      >
        <div className="rm-expert-knowledge-title">
          {KNOWLEDGE_LABELS[key] || key}
        </div>

        <div className="rm-expert-knowledge-list">
          {items.map((item, index) => (
            <div
              className="rm-expert-knowledge-item"
              key={`${key}-${index}`}
            >
              <div className="rm-expert-knowledge-text">
                {item.text}
              </div>

              <button
                type="button"
                className="rm-expert-source-link"
                onClick={() =>
                  onOpenDocument?.(item.source)
                }
                title={item.source}
              >
                {item.source_label || item.source}
              </button>
            </div>
          ))}
        </div>
      </div>
    );
  }


  // =======================================================
  // Selected Expert detail view
  // =======================================================

  if (selectedExpert) {
    const profile = selectedExpert.profile || {};
    const knowledge = profile.knowledge || {};
    const sourceProfiles = profile.source_profiles || [];

    return (
      <section className="rm-page rm-experts-page">

        <div className="rm-experts-detail-top">
          <button
            type="button"
            className="rm-button rm-button-secondary"
            onClick={() => setSelectedExpert(null)}
          >
            ← Back to Experts
          </button>

          <div className="rm-experts-detail-actions">
            <button
              type="button"
              className="rm-button rm-button-secondary"
              onClick={regenerateProfile}
              disabled={loading}
            >
              {loading
                ? "Refreshing..."
                : "Refresh profile"}
            </button>

            <button
              type="button"
              className="rm-button rm-button-primary"
              onClick={() =>
                onActivateExpert?.(selectedExpert)
              }
            >
              Ask this Expert
            </button>
          </div>
        </div>

        {error && (
          <div className="rm-banner-error">
            {error}
          </div>
        )}

        {(message || creating) && (
          <div className="rm-log-banner">
            {creating ? (
              <div className="rm-loading-state" role="status" aria-live="polite">
                <svg width="18" height="18" viewBox="0 0 50 50" className="rm-spinner" aria-hidden="true">
                  <circle cx="25" cy="25" r="20" fill="none" stroke="currentColor" strokeWidth="4" strokeLinecap="round" strokeDasharray="31.4 31.4" transform="rotate(-90 25 25)"></circle>
                </svg>
                <span style={{ marginLeft: 8 }}>
                  Building Research Expert — preparing profile...
                </span>
              </div>
            ) : (
              <div>{message}</div>
            )}
          </div>
        )}

        <div className="rm-card rm-expert-hero-card">

          <div className="rm-expert-type-label">
            Research Expert
          </div>

          <h1>{selectedExpert.name}</h1>

          <p className="rm-expert-focus">
            {selectedExpert.research_focus ||
              "No research focus was specified."}
          </p>

          <div className="rm-expert-meta-row">
            <span>
              {profile.source_count ??
                selectedExpert.sources?.length ??
                0}{" "}
              research source
              {(profile.source_count ??
                selectedExpert.sources?.length ??
                0) !== 1
                ? "s"
                : ""}
            </span>

            <span>•</span>

            <span>
              Created{" "}
              {selectedExpert.created_at
                ? new Date(
                    selectedExpert.created_at
                  ).toLocaleString()
                : ""}
            </span>
          </div>

          <div className="rm-expert-artifact-note">
            This Expert is a persistent research artifact
            grounded in the selected source materials.
            Questions asked through this Expert remain
            restricted to its saved research sources.
          </div>
        </div>


        {/* Sources */}

        <div className="rm-card rm-expert-section-card">
          <div className="rm-expert-section-head">
            <div>
              <h2>Research Sources</h2>
              <p>
                The Expert's knowledge boundary is defined by
                these saved research materials.
              </p>
            </div>
          </div>

          <div className="rm-expert-source-list">
            {(selectedExpert.sources || []).map(
              (source, index) => (
                <button
                  key={source}
                  type="button"
                  className="rm-expert-source-card"
                  onClick={() =>
                    onOpenDocument?.(source)
                  }
                >
                  <span className="rm-expert-source-number">
                    {index + 1}
                  </span>

                  <span className="rm-expert-source-name">
                    {profile.source_labels?.[index] ||
                      source}
                  </span>

                  <span className="rm-expert-source-open">
                    Open
                  </span>
                </button>
              )
            )}
          </div>
        </div>


        {/* Combined Expert knowledge */}

        <div className="rm-card rm-expert-section-card">

          <div className="rm-expert-section-head">
            <div>
              <h2>Expert Knowledge</h2>

              <p>
                Structured knowledge combined across the
                Expert's selected research sources.
              </p>
            </div>

            <span className="rm-badge rm-badge-success">
              Source-grounded
            </span>
          </div>

          {Object.keys(knowledge).length > 0 ? (
            <div className="rm-expert-knowledge-grid">

              {Object.entries(
                KNOWLEDGE_LABELS
              ).map(([key]) =>
                renderKnowledgeSection(
                  key,
                  knowledge[key]
                )
              )}

            </div>
          ) : (
            <div className="rm-empty-state">
              This Expert does not have a structured profile
              yet. Use Refresh profile to build it.
            </div>
          )}

        </div>


        {/* Paper-by-paper profiles */}

        {sourceProfiles.length > 0 && (
          <div className="rm-card rm-expert-section-card">

            <div className="rm-expert-section-head">
              <div>
                <h2>Knowledge by Source</h2>
                <p>
                  Inspect what each research paper contributes
                  to this Expert.
                </p>
              </div>
            </div>

            <div className="rm-expert-paper-profiles">

              {sourceProfiles.map((sourceProfile) => (

                <details
                  key={sourceProfile.source}
                  className="rm-expert-paper-profile"
                >

                  <summary>
                    <span>
                      {sourceProfile.source_label}
                    </span>

                    <span className="rm-expert-paper-mode">
                      {sourceProfile.knowledge_mode ===
                      "demo_saved"
                        ? "Validated map"
                        : "Structured extraction"}
                    </span>
                  </summary>

                  <div className="rm-expert-paper-sections">

                    {(sourceProfile.sections || []).map(
                      (section) => (

                        <div
                          key={section.title}
                          className="rm-expert-paper-section"
                        >

                          <div className="rm-expert-paper-section-title">
                            {section.title}
                          </div>

                          <ul>
                            {(section.bullets || []).map(
                              (bullet, index) => (
                                <li
                                  key={`${section.title}-${index}`}
                                >
                                  {bullet}
                                </li>
                              )
                            )}
                          </ul>

                        </div>
                      )
                    )}

                  </div>

                </details>

              ))}

            </div>

          </div>
        )}

        <div className="rm-card rm-expert-section-card">

          <div className="rm-expert-section-head">
            <div>
              <h2>Expert Conversations</h2>

              <p>
                Previous questions and grounded answers associated
                with this Research Expert.
              </p>
            </div>

            <span className="rm-library-count">
              {expertHistory.length}
            </span>
          </div>

          {expertHistoryLoading ? (

            <div className="rm-loading-state">
              Loading Expert conversation history...
            </div>

          ) : expertHistory.length === 0 ? (

            <div className="rm-empty-state">
              No questions have been asked through this Research Expert yet.
            </div>

          ) : (

            <div className="rm-expert-history-list">

              {expertHistory.map((item) => (

                <div
                  className="rm-expert-history-item"
                  key={item.id}
                >

                  <div className="rm-expert-history-date">
                    {item.created_at
                      ? new Date(
                          item.created_at
                        ).toLocaleString()
                      : ""}
                  </div>

                  <div className="rm-expert-history-question">
                    <div className="rm-expert-history-label">
                      Question
                    </div>

                    <div>
                      {item.question}
                    </div>
                  </div>

                  <div className="rm-expert-history-answer">
                    <div className="rm-expert-history-correction-head">
                      <div className="rm-expert-history-label">
                        Research Expert Answer
                      </div>

                      {item.corrected && item.correction && (
                        <span
                          className={`rm-badge ${
                            isCorrectionSupported(item.correction)
                              ? "rm-badge-success"
                              : "rm-badge-warning"
                          }`}
                        >
                          {isCorrectionSupported(item.correction)
                            ? "Human corrected · Supported"
                            : "Human corrected · Review suggested"}
                        </span>
                      )}
                    </div>

                    <div>
                      {item.corrected && item.correction?.corrected_answer
                        ? item.correction.corrected_answer
                        : item.answer}
                    </div>
                  </div>

                  {item.corrected && item.correction && (
                    <details className="rm-expert-history-original">
                      <summary>View original AI answer</summary>

                      <div className="rm-expert-history-original-body">
                        {item.answer}
                      </div>

                      {item.correction.note && (
                        <div className="rm-expert-history-correction-meta">
                          <strong>Human rationale:</strong>{" "}
                          {item.correction.note}
                        </div>
                      )}

                      {item.correction.support_note && (
                        <div className="rm-expert-history-correction-meta">
                          <strong>Evidence review:</strong>{" "}
                          {item.correction.support_note}
                        </div>
                      )}
                    </details>
                  )}

                  {Array.isArray(item.citations) &&
                    item.citations.length > 0 && (

                    <div className="rm-expert-history-sources">

                      <div className="rm-expert-history-label">
                        Sources
                      </div>

                      <div className="rm-expert-history-source-list">

                        {item.citations.map(
                          (citation, index) => (

                            <button
                              key={`${item.id}-${index}`}
                              type="button"
                              className="rm-expert-history-source"
                              onClick={() =>
                                onOpenDocument?.(
                                  citation.source
                                )
                              }
                            >
                              {citation.source ||
                                "Unknown source"}
                            </button>

                          )
                        )}

                      </div>

                    </div>

                  )}

                </div>

              ))}

            </div>

          )}

        </div>

      </section>
    );
  }


  // =======================================================
  // Expert library/list view
  // =======================================================

  return (
    <section className="rm-page rm-experts-page">

      <div className="rm-experts-page-header">

        <div>
          <h1>Research Experts</h1>

          <p>
            Create persistent, source-grounded research
            artifacts from selected scholarly materials.
          </p>
        </div>

        <div className="rm-experts-header-actions">

          <button
            type="button"
            className="rm-button rm-button-secondary"
            onClick={loadExperts}
            disabled={loading}
          >
            {loading
              ? "Refreshing..."
              : "Refresh"}
          </button>

          <button
            type="button"
            className="rm-button rm-button-primary"
            onClick={() =>
              setShowCreate((v) => !v)
            }
          >
            {showCreate
              ? "Close"
              : "Create Research Expert"}
          </button>

        </div>

      </div>


      {error && (
        <div className="rm-banner-error">
          {error}
        </div>
      )}

      {(message || creating) && (
        <div className="rm-log-banner">
          {creating ? (
            <div className="rm-loading-state" role="status" aria-live="polite">
              <svg width="18" height="18" viewBox="0 0 50 50" className="rm-spinner" aria-hidden="true">
                <circle cx="25" cy="25" r="20" fill="none" stroke="currentColor" strokeWidth="4" strokeLinecap="round" strokeDasharray="31.4 31.4" transform="rotate(-90 25 25)"></circle>
              </svg>
              <span style={{ marginLeft: 8 }}>
                Building Research Expert — preparing profile...
              </span>
            </div>
          ) : (
            <div>{message}</div>
          )}
        </div>
      )}


      {/* Creation area */}

      {showCreate && (
        <div className="rm-card rm-expert-create-card">

          <div className="rm-expert-create-head">
            <div>
              <h2>Create a Research Expert</h2>

              
            </div>
          </div>

          <div className="rm-expert-create-grid">

            <div className="rm-field">
              <label>Expert name</label>

              <input
                className="rm-input"
                value={expertName}
                onChange={(e) =>
                  setExpertName(e.target.value)
                }
                placeholder="e.g. ECG Foundation Model Expert"
              />
            </div>

            <div className="rm-field">
              <label>
                Research focus
              </label>

              <textarea
                className="rm-textarea"
                rows={4}
                value={researchFocus}
                onChange={(e) =>
                  setResearchFocus(e.target.value)
                }
                placeholder="e.g. ECG foundation models, representation learning and multimodal ECG analysis"
              />

              <div className="rm-field-help">
                Describe the topic or research purpose this
                Expert should represent.
              </div>
            </div>

          </div>


          <div className="rm-expert-create-sources">

            <div className="rm-expert-create-source-head">
              <div>
                <strong>Selected research materials</strong>

                <div className="rm-field-help">
                  These documents become the Expert's fixed
                  research knowledge boundary.
                </div>
              </div>

              <span className="rm-library-count">
                {selectedSources.length}
              </span>
            </div>


            {selectedSources.length > 0 ? (

              <div className="rm-expert-selected-source-list">

                {selectedSources.map(
                  (source, index) => (
                    <div
                      className="rm-expert-selected-source"
                      key={source}
                    >
                      <span>
                        {index + 1}.
                      </span>

                      <span title={source}>
                        {source}
                      </span>
                    </div>
                  )
                )}

              </div>

            ) : (

              <div className="rm-expert-no-sources">

                <div>
                  No research documents are currently selected.
                </div>

                <button
                  type="button"
                  className="rm-button rm-button-secondary rm-button-small"
                  onClick={onGoToAssistant}
                >
                  Choose documents
                </button>

              </div>

            )}

          </div>


          <div className="rm-expert-create-actions">

            <button
              type="button"
              className="rm-button rm-button-secondary"
              onClick={() =>
                setShowCreate(false)
              }
              disabled={creating}
            >
              Cancel
            </button>

            <button
              type="button"
              className="rm-button rm-button-primary"
              onClick={createExpert}
              disabled={
                creating ||
                !expertName.trim() ||
                selectedSources.length === 0
              }
            >
              {creating
                ? "Building Expert..."
                : "Create Expert"}
            </button>

          </div>

        </div>
      )}


      {/* Explanation */}

      <div className="rm-card rm-experts-intro-card">

        <div className="rm-experts-intro-mark">
          <img
            src="/research-expert-icon-small.png"
            alt=""
            className="rm-research-expert-icon-image"
            aria-hidden="true"
          />
        </div>

        <div>
          <div className="rm-experts-intro-title">
            How Research Experts Work ? 
          </div>

          <div className="rm-experts-intro-text">
            Each expert is grounded in a fixed set of scholarly sources and preserves structured knowledge that can be queried through AI RA.
          </div>
        </div>

      </div>


      {/* Saved Experts */}

      <div className="rm-experts-list-heading">
        <div>
          <h2>Saved Experts</h2>

          <p>
            Open, query, or manage your previously created expert workspaces.
          </p>
        </div>

        <span className="rm-library-count">
          {experts.length}
        </span>
      </div>


      {loading && experts.length === 0 ? (

        <div className="rm-loading-state">
          Loading Research Experts...
        </div>

      ) : experts.length === 0 ? (

        <div className="rm-card rm-experts-empty">
          <div className="rm-experts-empty-title">
            No Research Experts yet
          </div>

          <div className="rm-experts-empty-text">
            Select research documents in the Assistant and
            create your first persistent Expert.
          </div>
        </div>

      ) : (

        <div className="rm-experts-grid">

          {experts.map((expert) => {

            const sourceCount =
              expert.profile?.source_count ??
              expert.sources?.length ??
              0;

            return (
              <div
                className="rm-card rm-expert-card"
                key={expert.id}
              >

                <div className="rm-expert-card-top">

                  <div className="rm-expert-card-icon">
                    <img
                      src="/research-expert-icon-small.png"
                      alt=""
                      className="rm-research-expert-icon-image"
                      aria-hidden="true"
                    />
                  </div>

                  <div className="rm-expert-card-meta">
                    Research Expert
                  </div>

                </div>

                <div className="rm-expert-card-name">
                  {expert.name}
                </div>

                <div className="rm-expert-card-focus">
                  {expert.research_focus ||
                    "No research focus specified."}
                </div>

                <div className="rm-expert-card-stats">
                  <span>
                    {sourceCount} source
                    {sourceCount !== 1
                      ? "s"
                      : ""}
                  </span>

                  <span>•</span>

                  <span>
                    {expert.profile
                      ? "Profile ready"
                      : "Profile not built"}
                  </span>
                </div>

                <div className="rm-expert-card-date">
                  Created{" "}
                  {expert.created_at
                    ? new Date(
                        expert.created_at
                      ).toLocaleDateString()
                    : ""}
                </div>

                <div className="rm-expert-card-actions">

                  <button
                    type="button"
                    className="rm-button rm-button-primary rm-button-small"
                    onClick={() =>
                      openExpert(expert.id)
                    }
                  >
                    Open Expert
                  </button>

                  <button
                    type="button"
                    className="rm-button rm-button-secondary rm-button-small"
                    onClick={() =>
                      onActivateExpert?.(expert)
                    }
                  >
                    Ask Expert
                  </button>

                  <button
                    type="button"
                    className="rm-button rm-button-ghost rm-button-small"
                    disabled={
                      deletingId === expert.id
                    }
                    onClick={() =>
                      deleteExpert(expert)
                    }
                  >
                    {deletingId === expert.id
                      ? "Deleting..."
                      : "Delete"}
                  </button>

                </div>

              </div>
            );
          })}

        </div>

      )}

    </section>
  );
}